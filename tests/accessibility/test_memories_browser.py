import os

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.core.policies import Visibility
from apps.memories.models import Memory
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_033_memory_page_reflows_without_javascript(live_server):
    from playwright.sync_api import sync_playwright

    owner = get_user_model().objects.create_user(
        username="photographer", email="photographer@example.test", email_verified=True
    )
    profile = create_profile(owner)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(owner, PageKey.MEMORIES, enabled=True, visibility=Visibility.PUBLIC)
    memory = Memory.objects.create(
        owner=owner,
        title="Evening memory",
        story="An undated story.",
        visibility=Visibility.PUBLIC,
    )
    url = live_server.url + reverse(
        "memories:detail", args=[owner.username, memory.public_id]
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        for width in (320, 1280):
            page = browser.new_page(
                java_script_enabled=False, viewport={"width": width, "height": 720}
            )
            assert page.goto(url).ok
            assert page.get_by_role("heading", name=memory.title).is_visible()
            assert page.get_by_text(memory.story).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.keyboard.press("Tab")
            assert page.locator(":focus").inner_text() == "Skip to content"
            page.keyboard.press("Enter")
            assert page.locator(":focus").get_attribute("id") == "main"
            page.close()
        browser.close()
