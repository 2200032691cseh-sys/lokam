import os

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.core.policies import Visibility
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page
from apps.timeline.models import TimelineChapter, TimelineItem


@pytest.mark.skipif(
    os.environ.get("LOKAM_BROWSER_TESTS") != "1", reason="Requires Playwright and Edge"
)
@pytest.mark.django_db(transaction=True)
def test_lok_038_chapter_reflows_without_script(live_server):
    from playwright.sync_api import sync_playwright

    owner = get_user_model().objects.create_user(
        username="writer", email="writer@example.test", email_verified=True
    )
    profile = create_profile(owner)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(owner, PageKey.TIMELINE, enabled=True, visibility=Visibility.PUBLIC)
    chapter = TimelineChapter.objects.create(
        owner=owner, title="Childhood interests", visibility=Visibility.PUBLIC
    )
    entry = TimelineItem.objects.create(
        chapter=chapter, title="First astronomy book", visibility=Visibility.PUBLIC
    )
    url = live_server.url + reverse(
        "timeline:chapter", args=[owner.username, chapter.public_id]
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        for width in (320, 1280):
            page = browser.new_page(
                java_script_enabled=False, viewport={"width": width, "height": 720}
            )
            assert page.goto(url).ok
            assert page.get_by_role("heading", name=chapter.title).is_visible()
            assert page.get_by_text(entry.title).is_visible()
            assert page.locator("body").evaluate("body => body.scrollWidth") <= width
            page.keyboard.press("Tab")
            assert page.locator(":focus").inner_text() == "Skip to content"
            page.keyboard.press("Enter")
            assert page.locator(":focus").get_attribute("id") == "main"
            page.close()
        browser.close()
