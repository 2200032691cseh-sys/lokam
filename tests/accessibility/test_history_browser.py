import os

import pytest
from django.urls import reverse

from apps.catalogue.models import (
    Activity,
    CatalogueItem,
    Concept,
    Culture,
    Dish,
    HistoricalEntity,
    ItemKind,
    Language,
    LearningResource,
    MythologicalEntity,
    Place,
)


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("kind", "subtype", "detail"),
    [
        pytest.param(ItemKind.HISTORY, "event", "490 BCE", id="lok_024"),
        pytest.param(ItemKind.CULTURE, "festival", "Local festival", id="lok_025"),
        pytest.param(ItemKind.PLACE, "museum", "Location", id="lok_026"),
        pytest.param(ItemKind.DISH, "", "Food details", id="lok_027"),
        pytest.param(ItemKind.MYTHOLOGY, "folktale", "Tradition", id="lok_029"),
        pytest.param(ItemKind.CONCEPT, "school", "Context", id="lok_030"),
        pytest.param(ItemKind.ACTIVITY, "outdoor", "About this activity", id="lok_031"),
        pytest.param(ItemKind.LEARNING, "podcast", "Open resource", id="lok_032"),
        pytest.param(ItemKind.LANGUAGE, "language", "తెలుగు", id="lok_028"),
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
    elif kind == ItemKind.CULTURE:
        Culture.objects.create(item=item, local_name=detail)
    elif kind == ItemKind.PLACE:
        Place.objects.create(item=item, latitude=0, longitude=0)
    elif kind == ItemKind.DISH:
        Dish.objects.create(item=item, ingredients="Rice and herbs")
    elif kind == ItemKind.MYTHOLOGY:
        MythologicalEntity.objects.create(
            item=item, tradition_name="Storytelling fixture"
        )
    elif kind == ItemKind.CONCEPT:
        Concept.objects.create(item=item, scope_note="An introduction to a school.")
    elif kind == ItemKind.ACTIVITY:
        Activity.objects.create(item=item, overview="A short outdoor activity.")
    elif kind == ItemKind.LEARNING:
        LearningResource.objects.create(
            item=item, resource_url="https://example.org/podcast"
        )
    else:
        Language.objects.create(item=item, script_sample=detail)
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


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_026_leaflet_map_and_tile_failure_fallback(live_server, settings):
    from playwright.sync_api import sync_playwright

    settings.LOKAM_PUBLIC_MAP_TILES = True
    item = CatalogueItem.objects.create(
        kind=ItemKind.PLACE, title="Museum fixture", is_public=True
    )
    Place.objects.create(item=item, latitude=5, longitude=10)
    url = live_server.url + reverse("catalogue:detail", args=[item.public_id])
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 320, "height": 720})
        attempted = []

        def block_tile(route):
            attempted.append(route.request.url)
            route.abort()

        page.route("https://tile.openstreetmap.org/**", block_tile)
        assert page.goto(url).ok
        page.get_by_role("button", name="Show map").click()
        page.get_by_role("button", name=item.title).click()
        assert page.locator(".leaflet-popup-content").inner_text() == item.title
        assert not attempted
        page.get_by_role("button", name="Load OpenStreetMap background").click()
        page.get_by_text("The map background is unavailable.", exact=False).wait_for()
        assert attempted
        assert page.get_by_role("link", name="OpenStreetMap").is_visible()
        assert page.get_by_text("Latitude", exact=False).is_visible()
        browser.close()
