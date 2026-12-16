import os
from secrets import token_urlsafe

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_064_login_uses_normal_browser_csrf_without_script(live_server):
    from playwright.sync_api import sync_playwright

    password = token_urlsafe(20)
    member = get_user_model().objects.create_user(
        username="reader",
        email="reader@example.test",
        email_verified=True,
        password=password,
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(
            java_script_enabled=False, viewport={"width": 320, "height": 720}
        )
        assert page.goto(live_server.url + reverse("accounts:login")).ok
        page.get_by_label("Email").fill(member.email)
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Log in", exact=True).press("Enter")
        page.get_by_role("link", name="Your website").wait_for()
        assert page.locator("body").evaluate("body => body.scrollWidth") <= 320
        browser.close()
