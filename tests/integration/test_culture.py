from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, CatalogueRelationship, ItemKind
from apps.libraries.models import UserItem
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile


@pytest.mark.django_db
def test_lok_025_personal_heritage_is_private_and_searchable(client):
    owner = get_user_model().objects.create_user(
        username="curator", email="curator@example.test", email_verified=True
    )
    create_profile(owner)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    url = reverse("libraries:manual")
    data = {
        "kind": ItemKind.CULTURE,
        "title": "Family tradition",
        "subtype": "personal-heritage",
        "local_name": "ఉగాది",
    }
    assert (
        "subtype"
        in client.post(url, {**data, "subtype": "period"}).context["form"].errors
    )
    for _ in range(2):
        response = client.post(url, data)
        assert response.status_code == 302
    saved = UserItem.objects.get(owner=owner)
    assert saved.item.culture.local_name == data["local_name"]
    assert (
        client.post(
            response.url,
            {"state": saved.state, "visibility": "private", "note": "Family memory"},
        ).status_code
        == 302
    )
    assert UserItem.objects.get(pk=saved.pk).note == "Family memory"
    profile_url = reverse("profiles:page", args=[owner.username, PageKey.CULTURE])
    assert (
        b"Family tradition"
        in client.get(
            profile_url,
            {"query": data["local_name"], "culture_type": "personal-heritage"},
        ).content
    )
    client.logout()
    assert (
        client.get(reverse("catalogue:detail", args=[saved.item.public_id])).status_code
        == 404
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        CatalogueItem.objects.create(
            kind=ItemKind.CULTURE, subtype="personal-heritage", title="Private heritage"
        )


@pytest.mark.django_db
def test_lok_025_reviewed_cultural_links_are_alphabetical(client):
    culture_id = uuid4()
    source = {
        "source": "https://example.org/heritage",
        "revision": "1",
        "rights": "Citation only",
    }
    for _ in range(2):
        call_command(
            "curate_culture",
            culture_id,
            "festival",
            "Festival fixture",
            local_name="Local festival",
            **source,
        )
    culture = CatalogueItem.objects.get(public_id=culture_id)
    titles = [
        "Zither recording",
        "Winter cuisine",
        "Spring history",
        "Mountain language",
        "Autumn film",
    ]
    kinds = [
        ItemKind.MUSIC_RECORDING,
        ItemKind.CUISINE,
        ItemKind.HISTORY,
        ItemKind.LANGUAGE,
        ItemKind.MOVIE,
    ]
    for title, kind in zip(titles, kinds, strict=True):
        target = CatalogueItem.objects.create(title=title, kind=kind, is_public=True)
        call_command("record_culture_link", culture_id, target.public_id, **source)
    call_command("record_culture_link", culture_id, target.public_id, **source)
    edges = CatalogueRelationship.objects.filter(subject=culture)
    assert edges.count() == len(titles)
    assert edges.last().evidence.count() == 1
    url = reverse("catalogue:detail", args=[culture_id])
    html = client.get(url).content.decode()
    assert "Local festival" in html
    assert all(title not in html for title in titles)
    for edge in edges:
        call_command("verify_catalogue_edge", edge.pk, reviewed=True)
    html = client.get(url).content.decode()
    assert sorted(titles, key=html.index) == sorted(titles)
    target.is_public = False
    target.save(update_fields=["is_public"])
    assert target.title not in client.get(url).content.decode()
    with pytest.raises(CommandError):
        call_command("record_culture_link", culture_id, target.public_id, **source)
