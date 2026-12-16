import os

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.social.services import change_follow


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_049_lok_051_lok_052_lok_054_connection_controls(client, live_server):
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
    for width in (320, 1280):
        change_follow(reader, owner.username, "follow")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge")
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
            assert page.goto(live_server.url + reverse("social:notifications")).ok
            assert page.get_by_text("New follow request from reader.").is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.get_by_role("link", name="View connections").press("Enter")
            page.get_by_label("Username").fill(reader.username)
            page.get_by_role("button", name="Follow or request access").press("Enter")
            page.get_by_role("button", name="Cancel request").wait_for()
            page.get_by_label("Username").fill(reader.username)
            page.get_by_role("button", name="Block", exact=True).press("Enter")
            page.get_by_role("button", name="Unblock").wait_for()
            assert not page.get_by_role("button", name="Cancel request").is_visible()
            page.get_by_role("button", name="Unblock").press("Enter")
            page.get_by_text("No blocked accounts.").wait_for()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            assert page.goto(live_server.url + reverse("profiles:settings")).ok
            toggle = page.get_by_role(
                "checkbox", name="Show visitors public interests you have in common"
            )
            if not toggle.is_checked():
                toggle.press("Space")
            page.get_by_role("button", name="Save profile").press("Enter")
            page.get_by_text("Profile settings saved.").wait_for()
            assert toggle.is_checked()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.close()
            browser.close()
