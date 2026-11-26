from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, CatalogueRelationship, ItemKind
from apps.libraries.models import UserItem
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile


@pytest.mark.django_db
def test_lok_029_public_mythology_distinguishes_history_and_place(client):
    identifier = uuid4()
    destination = CatalogueItem.objects.create(
        kind=ItemKind.PLACE, title="River crossing", is_public=True
    )
    history = CatalogueItem.objects.create(
        kind=ItemKind.HISTORY, subtype="event", title="Recorded event", is_public=True
    )
    film = CatalogueItem.objects.create(
        kind=ItemKind.MOVIE, title="Related screen work", is_public=True
    )
    options = {
        "source": "https://example.org/tradition",
        "revision": "1",
        "rights": "Citation only",
    }
    with pytest.raises(CommandError):
        call_command(
            "curate_mythology",
            identifier,
            "folktale",
            "River story",
            history=destination.public_id,
            **options,
        )
    assert not CatalogueItem.objects.filter(public_id=identifier).exists()
    for _ in range(2):
        call_command(
            "curate_mythology",
            identifier,
            "folktale",
            "River story",
            tradition_name="Oral storytelling",
            history=history.public_id,
            place=destination.public_id,
            work=film.public_id,
            **options,
        )
    url = reverse("catalogue:detail", args=[identifier])
    html = client.get(url).content.decode()
    assert "Folktale" in html and "Oral storytelling" in html
    assert history.title not in html and destination.title not in html
    edges = CatalogueRelationship.objects.all()
    assert edges.count() == 3
    for edge in edges:
        assert edge.evidence.count() == 1
        call_command("verify_catalogue_edge", edge.pk, reviewed=True)
    html = client.get(url).content.decode()
    for value in (
        history.title,
        destination.title,
        film.title,
        "Place associated in the tradition",
        "Related historical context",
    ):
        assert value in html
    history_html = client.get(
        reverse("catalogue:detail", args=[history.public_id])
    ).content.decode()
    assert (
        "Historical event" in history_html
        and "Related story or tradition" in history_html
    )


@pytest.mark.django_db
def test_lok_029_private_religious_tradition_is_typed_and_scoped(client):
    owner = get_user_model().objects.create_user(
        username="reader", email="reader@example.test", email_verified=True
    )
    create_profile(owner)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    response = client.post(
        reverse("libraries:manual"),
        {
            "kind": ItemKind.MYTHOLOGY,
            "subtype": "religious-tradition",
            "title": "Personal tradition",
        },
    )
    assert response.status_code == 302
    saved = UserItem.objects.get(owner=owner)
    assert (
        client.post(
            response.url,
            {"state": "interest", "visibility": "private", "note": "Private context"},
        ).status_code
        == 302
    )
    url = reverse("profiles:page", args=[owner.username, PageKey.MYTHOLOGY])
    assert (
        b"Religious tradition"
        in client.get(url, {"mythology_type": "religious-tradition"}).content
    )
    assert (
        b"Personal tradition"
        not in client.get(url, {"mythology_type": "folktale"}).content
    )
    client.logout()
    assert client.get(url).status_code == 404
    assert (
        client.get(reverse("catalogue:detail", args=[saved.item.public_id])).status_code
        == 404
    )
