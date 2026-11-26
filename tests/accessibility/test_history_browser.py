import os

import pytest
from django.urls import reverse

from apps.catalogue.models import CatalogueItem, HistoricalEntity, ItemKind


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_024_history_detail_reflows_and_supports_keyboard(live_server):
    from playwright.sync_api import sync_playwright

    item = CatalogueItem.objects.create(
        kind=ItemKind.HISTORY,
        subtype="event",
        title="Historical event fixture",
        is_public=True,
    )
    HistoricalEntity.objects.create(item=item, start_year=-490, end_year=-489)
    url = live_server.url + reverse("catalogue:detail", args=[item.public_id])
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        for width in (320, 1280):
            page = browser.new_page(
                java_script_enabled=False, viewport={"width": width, "height": 720}
            )
            response = page.goto(url)
            assert response is not None and response.ok
            assert page.get_by_role("heading", level=1).inner_text() == item.title
            assert page.get_by_text("490 BCE").is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.keyboard.press("Tab")
            assert page.locator(":focus").inner_text() == "Skip to content"
            page.keyboard.press("Enter")
            assert page.locator(":focus").get_attribute("id") == "main"
            page.close()
        browser.close()
