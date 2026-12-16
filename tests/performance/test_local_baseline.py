import json
import math
import os
from time import perf_counter

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind, ItemTag, VocabularyTerm
from apps.jobs.services import claim, enqueue, finish
from apps.libraries.models import UserItem


def _measure(client, path, params):
    samples = []
    for _ in range(26):
        started = perf_counter()
        assert client.get(path, params).status_code == 200
        samples.append(round((perf_counter() - started) * 1000, 2))
    warm = sorted(samples[1:])
    return {
        "initial_ms": samples[0],
        "warm_p95_ms": warm[math.ceil(len(warm) * 0.95) - 1],
    }


@pytest.mark.skipif(
    os.environ.get("LOKAM_PERFORMANCE_TESTS") != "1", reason="Opt-in local baseline"
)
@pytest.mark.django_db(transaction=True)
def test_lok_065_local_search_discover_browser_and_claim(client, live_server):
    from playwright.sync_api import sync_playwright

    owner = get_user_model().objects.create_user(
        username="reader", email="reader@example.test", email_verified=True
    )
    items = CatalogueItem.objects.bulk_create(
        [
            CatalogueItem(
                kind=ItemKind.BOOK,
                title=f"River Atlas {n:04}",
                title_key=f"river atlas {n:04}",
                is_public=True,
            )
            for n in range(1000)
        ]
    )
    theme = VocabularyTerm.objects.create(kind="theme", label="Rivers")
    ItemTag.objects.bulk_create([ItemTag(item=item, term=theme) for item in items[:40]])
    UserItem.objects.create(owner=owner, item=items[0], favourite=True)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    results = {
        "search": _measure(
            client,
            reverse("search:index"),
            {"query": "River Atlas 0123", "scope": "catalogue"},
        ),
        "discover": _measure(client, reverse("discovery:discover"), {}),
    }
    queued = enqueue("ops-smoke", 1, "fixture-performance-monitor")
    job = claim()
    assert job.pk == queued.pk
    results["manual_claim_lag_ms"] = round(
        (timezone.now() - queued.available_at).total_seconds() * 1000, 2
    )
    assert finish(job)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.add_init_script("""
            window.vitals = {lcp: null, cls: 0, interaction_ms: null};
            new PerformanceObserver(list => {
                for (const entry of list.getEntries()) vitals.lcp = entry.startTime;
            }).observe({type: 'largest-contentful-paint', buffered: true});
            new PerformanceObserver(list => {
                for (const entry of list.getEntries()) if (!entry.hadRecentInput) vitals.cls += entry.value;
            }).observe({type: 'layout-shift', buffered: true});
            new PerformanceObserver(list => {
                for (const entry of list.getEntries()) if (entry.interactionId)
                    vitals.interaction_ms = Math.max(vitals.interaction_ms ?? 0, entry.duration);
            }).observe({type: 'event', buffered: true, durationThreshold: 16});
        """)
        page.context.add_cookies(
            [
                {
                    "name": "sessionid",
                    "value": client.cookies["sessionid"].value,
                    "url": live_server.url,
                }
            ]
        )
        assert page.goto(live_server.url + reverse("search:index")).ok
        page.wait_for_function("vitals.lcp !== null")
        page.keyboard.press("Tab")
        page.keyboard.press("Enter")
        results["browser_fixture"] = page.evaluate("vitals")
        browser.close()
    print("LOK-065 local synthetic baseline " + json.dumps(results, sort_keys=True))
