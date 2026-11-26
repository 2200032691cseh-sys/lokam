import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind
from apps.core.policies import Visibility
from apps.libraries.models import UserItem
from apps.memories.models import Memory
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page
from apps.timeline.models import TimelineChapter, TimelineItem


@pytest.mark.django_db
def test_lok_038_manual_chapters_reauthorize_every_linked_milestone(client):
    owner = get_user_model().objects.create_user(
        username="storyteller", email="storyteller@example.test", email_verified=True
    )
    profile = create_profile(owner)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    for key in (PageKey.TIMELINE, PageKey.BOOKS, PageKey.MEMORIES):
        update_page(owner, key, enabled=True, visibility=Visibility.PUBLIC)
    book = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="A saved book", is_public=True
    )
    saved = UserItem.objects.create(
        owner=owner, item=book, visibility=Visibility.PUBLIC
    )
    memory = Memory.objects.create(
        owner=owner, title="A shared memory", visibility=Visibility.PUBLIC
    )
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    profile_url = reverse("profiles:page", args=[owner.username, PageKey.TIMELINE])
    assert b"No chapters to show." in client.get(profile_url).content
    new = reverse("timeline:chapter-new")
    data = {"title": "A chapter", "position": 1, "visibility": "public"}
    assert (
        "end_date"
        in client.post(
            new, {**data, "start_date": "2025-02-03", "end_date": "2025-01-01"}
        )
        .context["form"]
        .errors
    )
    assert client.post(new, data).status_code == 302
    chapter = TimelineChapter.objects.get(owner=owner)
    assert chapter.start_date is None and chapter.end_date is None
    add = reverse("timeline:item-add", args=[chapter.public_id])
    base = {"position": 2, "kind": "discovery", "visibility": "public"}
    assert (
        "title"
        in client.post(add, {**base, "saved_item": saved.pk, "memory": memory.pk})
        .context["form"]
        .errors
    )
    for extra in (
        {"title": "A custom milestone", "position": 1},
        {"saved_item": saved.pk, "note": "A book milestone"},
        {"memory": memory.pk, "note": "A memory milestone"},
    ):
        assert client.post(add, {**base, **extra}).status_code == 302
    detail = reverse("timeline:chapter", args=[owner.username, chapter.public_id])
    visitor = Client()
    html = visitor.get(detail).content.decode()
    assert html.index("A custom milestone") < html.index(book.title)
    assert memory.title in html and "A memory milestone" in html
    update_page(owner, PageKey.BOOKS, enabled=False, visibility=Visibility.PUBLIC)
    memory.visibility = Visibility.PRIVATE
    memory.save(update_fields=["visibility"])
    html = visitor.get(detail).content.decode()
    for text in (book.title, memory.title, "A book milestone", "A memory milestone"):
        assert text not in html
    assert "A custom milestone" in html
    assert book.title in client.get(detail).content.decode()
    assert book.title not in client.get(detail, {"preview": "public"}).content.decode()
    update_page(owner, PageKey.TIMELINE, enabled=False, visibility=Visibility.PUBLIC)
    assert visitor.get(detail).status_code == 404
    with pytest.raises(IntegrityError), transaction.atomic():
        TimelineItem.objects.create(chapter=chapter)
