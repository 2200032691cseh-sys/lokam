import os

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.catalogue.models import CatalogueItem, ItemKind
from apps.collections.models import Collection, CollectionItem
from apps.core.policies import Visibility
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_034_public_collection_supports_keyboard_without_script(live_server):
    from playwright.sync_api import sync_playwright

    owner = get_user_model().objects.create_user(
        username="curator", email="curator@example.test", email_verified=True
    )
    profile = create_profile(owner)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(owner, PageKey.COLLECTIONS, enabled=True, visibility=Visibility.PUBLIC)
    item = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="A related book", is_public=True
    )
    collection = Collection.objects.create(
        owner=owner,
        title="Reading collection",
        scope=Collection.Scope.GENERAL,
        visibility=Visibility.PUBLIC,
    )
    CollectionItem.objects.create(
        collection=collection, catalogue_item=item, position=0
    )
    url = live_server.url + reverse("collections:detail", args=[collection.public_id])
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        for width in (320, 1280):
            page = browser.new_page(
                java_script_enabled=False, viewport={"width": width, "height": 720}
            )
            assert page.goto(url).ok
            assert page.get_by_role("heading", name=collection.title).is_visible()
            assert page.get_by_role("link", name=item.title).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.keyboard.press("Tab")
            assert page.locator(":focus").inner_text() == "Skip to content"
            page.keyboard.press("Enter")
            assert page.locator(":focus").get_attribute("id") == "main"
            page.close()
        browser.close()
