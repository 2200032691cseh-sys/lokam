import os

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_055_import_preview_and_confirmation_without_script(client, live_server):
    from playwright.sync_api import sync_playwright

    owner = get_user_model().objects.create_user(
        username="owner", email="owner@example.test", email_verified=True
    )
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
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
            assert page.goto(live_server.url + reverse("portability:import")).ok
            page.get_by_label("Format").select_option("text")
            page.get_by_label("Or paste one title per line").fill("An imported book")
            page.get_by_role("button", name="Preview import").press("Enter")
            assert page.get_by_text("An imported book", exact=False).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.get_by_role("button", name="Confirm import").press("Enter")
            assert page.get_by_text("Import status Ready").is_visible()
            page.close()
        browser.close()
