import os
from secrets import token_urlsafe

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_057_erasure_confirmation_without_script(
    client, live_server, settings, tmp_path
):
    from playwright.sync_api import sync_playwright

    settings.STORAGES = {
        **settings.STORAGES,
        "erasure": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": tmp_path},
        },
    }
    password = token_urlsafe(20)
    owner = get_user_model().objects.create_user(
        username="owner",
        email="owner@example.test",
        email_verified=True,
        password=password,
    )
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(java_script_enabled=False)
        page.context.add_cookies(
            [
                {
                    "name": "sessionid",
                    "value": client.cookies["sessionid"].value,
                    "url": live_server.url,
                }
            ]
        )
        assert page.goto(live_server.url + reverse("portability:erase")).ok
        for width in (1280, 320):
            page.set_viewport_size({"width": width, "height": 720})
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
        page.get_by_label("Current password").fill(password)
        page.get_by_role("checkbox").press("Space")
        page.get_by_role("button", name="Delete account").press("Enter")
        assert page.get_by_role(
            "heading", name="Account deletion requested"
        ).is_visible()
        browser.close()
