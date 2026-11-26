from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, CatalogueRelationship, ItemKind
from apps.libraries.models import UserItem
from apps.libraries.services import save_item
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile


@pytest.mark.django_db
def test_lok_032_formats_share_learning_page_and_private_links(client):
    owner = get_user_model().objects.create_user(
        username="learner", email="learner@example.test", email_verified=True
    )
    create_profile(owner)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    manual = reverse("libraries:manual")
    for title, subtype in (
        ("Lecture fixture", "lecture"),
        ("Video fixture", "video"),
        ("Podcast fixture", "podcast"),
    ):
        assert (
            client.post(
                manual, {"kind": ItemKind.LEARNING, "subtype": subtype, "title": title}
            ).status_code
            == 302
        )
    saved = UserItem.objects.get(owner=owner, item__subtype="podcast")
    edit = reverse("libraries:edit", args=[saved.public_id])
    data = {
        "state": "interest",
        "visibility": "private",
        "favourite": "on",
        "note": "Personal reading note",
    }
    invalid = client.post(edit, {**data, "learning-feed_url": "ftp://example.org/feed"})
    assert "feed_url" in invalid.context["annotation_form"].errors
    assert (
        client.post(
            edit, {**data, "learning-feed_url": "https://example.org/feed"}
        ).status_code
        == 302
    )
    assert b"Open RSS or Atom feed" in client.get(edit).content
    page = reverse("profiles:page", args=[owner.username, PageKey.LEARNING])
    content = client.get(page).content
    for title in (b"Lecture fixture", b"Video fixture", b"Podcast fixture"):
        assert title in content
    assert (
        b"Personal reading note" not in content and b"example.org/feed" not in content
    )
    assert (
        b"Podcast fixture"
        in client.get(page, {"learning_type": "podcast", "favourite": "on"}).content
    )
    client.logout()
    assert client.get(page).status_code == 404


@pytest.mark.django_db
def test_lok_032_source_backed_learning_links_and_discovery(client):
    identifier = uuid4()
    topic = CatalogueItem.objects.create(
        kind=ItemKind.CONCEPT, title="Topic fixture", is_public=True
    )
    options = {
        "source": "https://example.org/about",
        "revision": "1",
        "rights": "Citation only",
        "related": [topic.public_id],
        "resource_url": "https://example.org/lecture",
    }
    with pytest.raises(CommandError):
        call_command(
            "curate_learning",
            identifier,
            "lecture",
            "Learning example",
            feed_url="ftp://example.org/feed",
            **options,
        )
    assert not CatalogueItem.objects.filter(public_id=identifier).exists()
    for _ in range(2):
        call_command(
            "curate_learning",
            identifier,
            "lecture",
            "Learning example",
            feed_url="https://example.org/feed",
            **options,
        )
    item = CatalogueItem.objects.get(public_id=identifier)
    edge = CatalogueRelationship.objects.get(subject=item)
    assert edge.evidence.count() == 1
    html = client.get(reverse("catalogue:detail", args=[identifier])).content.decode()
    assert "https://example.org/lecture" in html and "https://example.org/feed" in html
    assert topic.title not in html
    call_command("verify_catalogue_edge", edge.pk, reviewed=True)
    owner = get_user_model().objects.create_user(
        username="learner", email="learner@example.test", email_verified=True
    )
    save_item(owner, topic)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    result = client.get(reverse("discovery:discover"), {"kind": ItemKind.LEARNING})
    assert [candidate.item for candidate in result.context["recommendations"]] == [item]
