import os

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_049_connections_request_by_keyboard(client, live_server):
    from playwright.sync_api import sync_playwright

    users = get_user_model()
    owner = users.objects.create_user(
        username="owner", email="owner@example.test", email_verified=True
    )
    reader = users.objects.create_user(
        username="reader", email="reader@example.test", email_verified=True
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
            assert page.goto(live_server.url + reverse("social:connections")).ok
            page.get_by_label("Username").fill(reader.username)
            page.get_by_role("button", name="Follow or request access").press("Enter")
            page.get_by_role("button", name="Cancel request").wait_for()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.close()
        browser.close()
