from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, CatalogueRelationship, ItemKind
from apps.libraries.models import UserItem
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile


@pytest.mark.django_db
def test_lok_031_experience_requires_neither_date_nor_score(client):
    owner = get_user_model().objects.create_user(
        username="explorer", email="explorer@example.test", email_verified=True
    )
    create_profile(owner)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    for _ in range(2):
        response = client.post(
            reverse("libraries:manual"),
            {
                "kind": ItemKind.ACTIVITY,
                "subtype": "outdoor",
                "title": "Evening walk",
            },
        )
        assert response.status_code == 302
    saved = UserItem.objects.get(owner=owner)
    assert saved.item.year is None
    assert "rating" not in client.get(response.url).context["form"].fields
    assert (
        client.post(
            response.url,
            {
                "state": "interest",
                "visibility": "private",
                "favourite": "on",
                "note": "Private memory",
            },
        ).status_code
        == 302
    )
    saved.refresh_from_db()
    assert saved.note == "Private memory"
    url = reverse("profiles:page", args=[owner.username, PageKey.ACTIVITIES])
    assert (
        b"Evening walk"
        in client.get(url, {"activity_type": "outdoor", "favourite": "on"}).content
    )
    client.logout()
    assert client.get(url).status_code == 404


@pytest.mark.django_db
def test_lok_031_reviewed_destinations_and_learning_links(client):
    identifier = uuid4()
    place = CatalogueItem.objects.create(
        kind=ItemKind.PLACE, title="Forest trail", is_public=True
    )
    resource = CatalogueItem.objects.create(
        kind=ItemKind.LEARNING, title="Outdoor field guide", is_public=True
    )
    call_command(
        "curate_activity",
        identifier,
        "outdoor",
        "Nature walk",
        overview="A short walking activity.",
        related=[place.public_id, resource.public_id],
        source="https://example.org/activities",
        revision="1",
        rights="Citation only",
    )
    url = reverse("catalogue:detail", args=[identifier])
    before = client.get(url).content.decode()
    assert place.title not in before and resource.title not in before
    for edge in CatalogueRelationship.objects.filter(subject__public_id=identifier):
        call_command("verify_catalogue_edge", edge.pk, reviewed=True)
    after = client.get(url).content.decode()
    assert place.title in after and resource.title in after
