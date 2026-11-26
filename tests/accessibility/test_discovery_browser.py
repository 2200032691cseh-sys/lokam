import os

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import (
    CatalogueItem,
    ItemKind,
    ItemTag,
    SourceProvider,
    VocabularyTerm,
)
from apps.catalogue.services import record_source


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_041_discovery_category_is_keyboard_operable_without_script(
    client, live_server
):
    from playwright.sync_api import sync_playwright

    member = get_user_model().objects.create_user(
        username="viewer", email="viewer@example.test", email_verified=True
    )
    client.force_login(member)
    session = client.session
    session[SESSION_GENERATION_KEY] = member.session_generation
    session.save()
    item = CatalogueItem.objects.create(
        kind=ItemKind.LEARNING,
        subtype="video",
        title="A learning video",
        is_public=True,
    )
    record_source(
        item,
        provider=SourceProvider.MANUAL,
        reference="title",
        revision="1",
        url="https://example.org/video",
        fields={"title"},
        licence="Citation only",
        show_credit=True,
    )
    url = live_server.url + reverse("discovery:discover")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        for width in (320, 1280):
            page = browser.new_page(
                java_script_enabled=False, viewport={"width": width, "height": 720}
            )
            page.context.add_cookies(
                [
                    {
                        "name": "sessionid",
                        "value": client.cookies["sessionid"].value,
                        "url": live_server.url,
                    }
                ]
            )
            assert page.goto(url).ok
            page.get_by_label("Category", exact=True).select_option("unexpected")
            page.get_by_role("button", name="Filter").press("Enter")
            assert page.get_by_role("link", name=item.title).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.close()
        browser.close()


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_046_lok_047_discovery_forms_with_keyboard_and_no_script(
    client, live_server
):
    from playwright.sync_api import sync_playwright

    member = get_user_model().objects.create_user(
        username="reader", email="reader@example.test", email_verified=True
    )
    client.force_login(member)
    session = client.session
    session[SESSION_GENERATION_KEY] = member.session_generation
    session.save()
    film = CatalogueItem.objects.create(
        title="Film about wildlife", kind=ItemKind.MOVIE, is_public=True
    )
    theme = VocabularyTerm.objects.create(kind="theme", label="Wildlife")
    ItemTag.objects.create(item=film, term=theme)
    url = live_server.url + reverse("discovery:interests")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        for width in (320, 1280):
            page = browser.new_page(
                java_script_enabled=False, viewport={"width": width, "height": 720}
            )
            page.context.add_cookies(
                [
                    {
                        "name": "sessionid",
                        "value": client.cookies["sessionid"].value,
                        "url": live_server.url,
                    }
                ]
            )
            assert page.goto(url).ok
            checkbox = page.get_by_role("checkbox", name=theme.label)
            if not checkbox.is_checked():
                checkbox.press("Space")
            assert checkbox.is_checked()
            page.get_by_role("button", name="Save interests").press("Enter")
            assert page.get_by_role("link", name=film.title).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.get_by_role("button", name="Dismiss", exact=True).press("Enter")
            assert not page.get_by_role("link", name=film.title).is_visible()
            page.get_by_role("link", name="Reset recommendations").press("Enter")
            page.get_by_role("button", name="Reset recommendations").press("Enter")
            assert page.get_by_text("Recommendations reset.").is_visible()
            page.close()
        browser.close()
