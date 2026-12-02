import os
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile

AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22a", "wcag22aa"]


@pytest.mark.skipif(
    not os.environ.get("LOKAM_AXE_SCRIPT"),
    reason="Requires the verified axe-core browser script",
)
@pytest.mark.django_db(transaction=True)
def test_lok_063_axe_profile_pages_and_core_workflows(client, live_server):
    from playwright.sync_api import sync_playwright

    member = get_user_model().objects.create_user(
        username="fixture",
        email="fixture@example.test",
        email_verified=True,
        is_staff=True,
    )
    create_profile(member)
    client.force_login(member)
    session = client.session
    session[SESSION_GENERATION_KEY] = member.session_generation
    session.save()
    profile_paths = [
        (
            key,
            reverse("profiles:home", args=[member.username])
            if key == PageKey.HOME
            else reverse("profiles:page", args=[member.username, key]),
        )
        for key in PageKey.values
    ]
    route_names = (
        "landing",
        "search:index",
        "libraries:add",
        "libraries:index",
        "discovery:discover",
        "discovery:interests",
        "discovery:reset",
        "profiles:settings",
        "social:connections",
        "social:notifications",
        "portability:import",
        "portability:export",
        "portability:erase",
        "moderation:appeals",
    )
    paths = profile_paths + [(name, reverse(name)) for name in route_names]
    paths.extend(
        (f"policy-{slug}", reverse("policy-review", args=[slug]))
        for slug in ("help", "about", "privacy", "terms", "community", "credits")
    )
    findings = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 320, "height": 720})
        page.context.add_cookies(
            [
                {
                    "name": "sessionid",
                    "value": client.cookies["sessionid"].value,
                    "url": live_server.url,
                }
            ]
        )
        for label, path in paths:
            response = page.goto(live_server.url + path, wait_until="load")
            assert response and response.ok and response.url.endswith(path), label
            if page.get_by_role("heading", level=1).count() != 1:
                findings.append((label, "top-level-heading", []))
            page.add_script_tag(path=Path(os.environ["LOKAM_AXE_SCRIPT"]))
            results = page.evaluate(
                "(tags) => axe.run({ runOnly: { type: 'tag', values: tags } })",
                AXE_TAGS,
            )
            findings.extend(
                (label, issue["id"], [node["target"] for node in issue["nodes"]])
                for issue in results["violations"]
            )
            if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
                findings.append((label, "reflow", []))
        page.goto(live_server.url + reverse("landing"))
        page.keyboard.press("Tab")
        assert (
            page.evaluate("document.activeElement.textContent.trim()")
            == "Skip to content"
        )
        page.keyboard.press("Enter")
        assert page.evaluate("document.activeElement.id") == "main"
        page.set_viewport_size({"width": 1280, "height": 720})
        page.add_style_tag(content="html { zoom: 2; }")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()
    assert not findings, findings
