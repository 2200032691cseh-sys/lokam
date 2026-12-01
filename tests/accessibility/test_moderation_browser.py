import os

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.urls import reverse
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts.middleware import SESSION_GENERATION_KEY


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_053_staff_gate_by_keyboard_without_script(client, live_server):
    from playwright.sync_api import sync_playwright

    staff = get_user_model().objects.create_user(
        username="reviewer",
        email="reviewer@example.test",
        email_verified=True,
        is_staff=True,
    )
    staff.user_permissions.add(
        Permission.objects.get(
            content_type__app_label="moderation", codename="review_report"
        )
    )
    device = TOTPDevice.objects.create(user=staff, name="Test authenticator")
    client.force_login(staff)
    session = client.session
    session[SESSION_GENERATION_KEY] = staff.session_generation
    session.save()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(
            java_script_enabled=False, viewport={"width": 320, "height": 720}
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
        assert page.goto(live_server.url + reverse("moderation:queue")).ok
        assert page.get_by_role("heading", name="Verify staff access").is_visible()
        assert page.locator("body").evaluate("body => body.scrollWidth") <= 320
        page.get_by_role("combobox").select_option(label=device.name)
        page.get_by_label("Authenticator code").fill(str(totp(device.bin_key)).zfill(6))
        page.get_by_role("button", name="Verify", exact=True).press("Enter")
        page.get_by_role("heading", name="Moderation queue").wait_for()
        for width in (320, 1280):
            page.set_viewport_size({"width": width, "height": 720})
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
        browser.close()
