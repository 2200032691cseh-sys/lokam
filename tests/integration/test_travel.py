from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind, Place
from apps.collections.models import Collection
from apps.libraries.models import UserItem
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile


def member(client, username):
    user = get_user_model().objects.create_user(
        username=username, email=f"{username}@example.test", email_verified=True
    )
    create_profile(user)
    client.force_login(user)
    session = client.session
    session[SESSION_GENERATION_KEY] = user.session_generation
    session.save()
    return user


@pytest.mark.django_db
def test_lok_026_private_locations_and_collections(client, settings):
    settings.LOKAM_PUBLIC_MAP_TILES = True
    owner = member(client, "traveller")
    manual = reverse("libraries:manual")
    data = {
        "kind": ItemKind.PLACE,
        "subtype": "museum",
        "title": "My destination",
        "latitude": "0",
    }
    assert "longitude" in client.post(manual, data).context["form"].errors
    for _ in range(2):
        response = client.post(manual, {**data, "longitude": "-12.12345"})
        assert response.status_code == 302
    saved = UserItem.objects.get(owner=owner)
    assert saved.item.place.longitude == Decimal("-12.12345")
    assert (
        client.post(
            response.url, {"state": "visited", "visibility": "private"}
        ).status_code
        == 302
    )
    travel_url = reverse("profiles:page", args=[owner.username, PageKey.TRAVEL])
    html = client.get(travel_url, {"state": "visited"}).content.decode()
    assert "My destination" in html and "Visited" in html
    assert 'data-latitude="0.00000"' in html
    assert "data-show-tiles" not in html
    assert (
        "My destination"
        not in client.get(travel_url, {"state": "want-visit"}).content.decode()
    )
    collection_url = reverse("collections:travel-new")
    response = client.post(
        collection_url, {"title": "Weekend trips", "destinations": [saved.pk]}
    )
    assert response.status_code == 302
    collection = Collection.objects.get(owner=owner)
    assert collection.entries.get().saved_item == saved
    assert "My destination" in client.get(response.url).content.decode()
    member(client, "visitor")
    assert client.get(response.url).status_code == 404
    assert (
        "destinations"
        in client.post(
            collection_url, {"title": "Other trip", "destinations": [saved.pk]}
        )
        .context["form"]
        .errors
    )
    assert client.get(travel_url).status_code == 404
    with pytest.raises(IntegrityError), transaction.atomic():
        Place.objects.filter(item=saved.item).update(latitude=91)


@pytest.mark.django_db
def test_lok_026_public_place_typed_import_and_tile_opt_in(
    client, monkeypatch, settings
):
    from apps.catalogue.identifiers import Namespace
    from apps.catalogue.models import SourceProvider
    from apps.integrations.adapters import _wikidata_candidate
    from apps.integrations.persistence import import_candidate

    entity = {
        "id": "Q101",
        "lastrevid": 42,
        "claims": {
            "P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q33506"}}}}],
            "P625": [
                {
                    "mainsnak": {
                        "datavalue": {
                            "value": {
                                "globe": "http://www.wikidata.org/entity/Q2",
                                "latitude": 5.25,
                                "longitude": 12.125,
                            }
                        }
                    }
                },
            ],
        },
    }
    candidate = _wikidata_candidate("Q101", entity, ItemKind.PLACE, "Museum fixture")
    assert (candidate.namespace, candidate.provider, candidate.subtype) == (
        Namespace.WIKIDATA,
        SourceProvider.WIKIDATA,
        "museum",
    )
    item = import_candidate(candidate)
    assert import_candidate(candidate).pk == item.pk
    assert CatalogueItem.objects.get(pk=item.pk).place.latitude == Decimal("5.25000")
    assert "coordinates" in item.sources.get().fields
    url = reverse("catalogue:detail", args=[item.public_id])
    assert b"data-show-tiles" not in client.get(url).content
    settings.LOKAM_PUBLIC_MAP_TILES = True
    assert b"data-show-tiles" in client.get(url).content
