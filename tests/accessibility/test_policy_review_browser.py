import os

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_059_draft_navigation_uses_keyboard_without_script(client, live_server):
    from playwright.sync_api import sync_playwright

    user = get_user_model().objects.create_user(
        username="reviewer",
        email="reviewer@example.test",
        email_verified=True,
        is_staff=True,
    )
    client.force_login(user)
    session = client.session
    session[SESSION_GENERATION_KEY] = user.session_generation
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
            assert page.goto(
                live_server.url + reverse("policy-review", args=["help"])
            ).ok
            page.get_by_role("link", name="Privacy", exact=True).press("Enter")
            assert page.get_by_role("heading", name="Privacy", exact=True).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.close()
        browser.close()
