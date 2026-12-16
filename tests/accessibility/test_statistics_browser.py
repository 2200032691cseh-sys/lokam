import os

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.catalogue.models import CatalogueItem, ItemKind
from apps.core.policies import Visibility
from apps.libraries.models import UserItem
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_037_statistics_has_text_counts_without_script(live_server):
    from playwright.sync_api import sync_playwright

    owner = get_user_model().objects.create_user(
        username="reader", email="reader@example.test", email_verified=True
    )
    profile = create_profile(owner)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    for key in (PageKey.BOOKS, PageKey.STATISTICS):
        update_page(owner, key, enabled=True, visibility=Visibility.PUBLIC)
    item = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="Book example", is_public=True
    )
    UserItem.objects.create(owner=owner, item=item, visibility=Visibility.PUBLIC)
    url = live_server.url + reverse(
        "profiles:page", args=[owner.username, PageKey.STATISTICS]
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        for width in (320, 1280):
            page = browser.new_page(
                java_script_enabled=False, viewport={"width": width, "height": 720}
            )
            assert page.goto(url).ok
            table = page.get_by_role("table")
            assert table.get_by_role("rowheader", name=ItemKind.BOOK.label).is_visible()
            assert table.get_by_role("cell", name="1", exact=True).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.close()
        browser.close()
