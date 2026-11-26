import os
import re

import pytest
from django.urls import reverse

from apps.catalogue.models import CatalogueAlias, CatalogueItem, ItemKind


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_040_telugu_search_works_with_keyboard_and_no_script(live_server):
    from playwright.sync_api import sync_playwright

    item = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="Language fixture", is_public=True
    )
    CatalogueAlias.objects.create(item=item, title="తెలుగు బాట", language="te")
    url = live_server.url + reverse("search:index")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        for width in (320, 1280):
            page = browser.new_page(
                java_script_enabled=False, viewport={"width": width, "height": 720}
            )
            assert page.goto(url).ok
            field = page.get_by_label(re.compile(r"^Search:?$"))
            field.fill("బాట")
            field.press("Enter")
            assert page.get_by_role("link", name=item.title).is_visible()
            assert page.get_by_text("1 result", exact=True).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.close()
        browser.close()
