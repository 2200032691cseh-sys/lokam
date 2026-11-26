import os

import pytest
from django.urls import reverse

from apps.catalogue.models import CatalogueItem, Culture, HistoricalEntity, ItemKind


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("kind", "subtype", "detail"),
    [
        pytest.param(ItemKind.HISTORY, "event", "490 BCE", id="lok_024"),
        pytest.param(ItemKind.CULTURE, "festival", "Local festival", id="lok_025"),
    ],
)
def test_detail_reflows_and_supports_keyboard(live_server, kind, subtype, detail):
    from playwright.sync_api import sync_playwright

    item = CatalogueItem.objects.create(
        kind=kind,
        subtype=subtype,
        title="Catalogue subject fixture",
        is_public=True,
    )
    if kind == ItemKind.HISTORY:
        HistoricalEntity.objects.create(item=item, start_year=-490, end_year=-489)
    else:
        Culture.objects.create(item=item, local_name=detail)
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
            assert page.get_by_text(detail, exact=True).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.keyboard.press("Tab")
            assert page.locator(":focus").inner_text() == "Skip to content"
            page.keyboard.press("Enter")
            assert page.locator(":focus").get_attribute("id") == "main"
            page.close()
        browser.close()
