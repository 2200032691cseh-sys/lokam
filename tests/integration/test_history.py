import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.identifiers import Namespace
from apps.catalogue.models import CatalogueItem, HistoricalEntity, ItemKind
from apps.catalogue.relationships import verify_edge
from apps.catalogue.services import bind_identifier
from apps.integrations.adapters import search_external
from apps.integrations.wikidata_graph import import_wikidata_edges
from apps.libraries.models import UserItem
from apps.profiles.services import create_profile


def statement(entity_id, prop, value):
    return {
        "id": f"{entity_id}${prop}",
        "rank": "normal",
        "mainsnak": {"datavalue": {"value": value}},
    }


def sign_in(client, user):
    client.force_login(user)
    session = client.session
    session[SESSION_GENERATION_KEY] = user.session_generation
    session.save()


@pytest.mark.django_db
def test_lok_024_provider_save_and_reviewed_cross_domain_discovery(client, monkeypatch):
    owner = get_user_model().objects.create_user(
        username="historian", email="history@example.test", email_verified=True
    )
    sign_in(client, owner)
    event = {
        "id": "Q101",
        "lastrevid": 42,
        "labels": {"en": {"value": "Ancient event"}},
        "claims": {
            "P31": [statement("Q101", "P31", {"id": "Q178561"})],
            "P580": [
                statement(
                    "Q101",
                    "P580",
                    {"time": "-00000490-01-01T00:00:00Z", "precision": 9},
                )
            ],
            "P582": [
                statement(
                    "Q101", "P582", {"time": "-0489-01-01T00:00:00Z", "precision": 9}
                )
            ],
            "P276": [statement("Q101", "P276", {"id": "Q102"})],
        },
    }

    def fetch(provider, path, **kwargs):
        if provider == "wikidata-search":
            return {"search": [{"id": "Q101"}]}
        return {"entities": {"Q101": event}}

    monkeypatch.setattr(
        "apps.libraries.views.search_external",
        lambda kind, query: search_external(kind, query, fetch=fetch),
    )
    response = client.get(
        reverse("libraries:add"),
        {"kind": ItemKind.HISTORY, "query": "Ancient", "external": "yes"},
    )
    candidate, token = response.context["external_matches"][0]
    assert (candidate.subtype, candidate.year, candidate.end_year) == (
        "event",
        -490,
        -489,
    )
    for _ in range(2):
        assert (
            client.post(
                reverse("libraries:save-external"), {"candidate": token}
            ).status_code
            == 302
        )
    saved = UserItem.objects.select_related("item").get(owner=owner)
    museum = CatalogueItem.objects.create(
        kind=ItemKind.PLACE, subtype="museum", title="History museum", is_public=True
    )
    film = CatalogueItem.objects.create(
        kind=ItemKind.MOVIE,
        subtype="documentary",
        title="Historic documentary",
        is_public=True,
    )
    bind_identifier(museum, Namespace.WIKIDATA, "Q102")
    bind_identifier(film, Namespace.WIKIDATA, "Q103")
    edges = import_wikidata_edges(
        {
            "Q101": event,
            "Q102": {"id": "Q102", "lastrevid": 1},
            "Q103": {
                "id": "Q103",
                "lastrevid": 2,
                "claims": {"P921": [statement("Q103", "P921", {"id": "Q101"})]},
            },
        }
    )
    assert len(edges) == 2
    assert all(edge.evidence.exists() for edge in edges)
    url = reverse("catalogue:detail", args=[saved.item.public_id])
    assert b"Historic documentary" not in client.get(url).content
    for edge in edges:
        verify_edge(edge.pk)
    html = client.get(url).content
    for expected in (
        b"490 BCE",
        b"489 BCE",
        b"Historical event",
        b"History museum",
        b"Historic documentary",
    ):
        assert expected in html
    html = client.get(reverse("discovery:discover")).content
    assert b"History museum" in html and b"Historic documentary" in html
    with pytest.raises(IntegrityError), transaction.atomic():
        HistoricalEntity.objects.filter(item=saved.item).update(end_year=-491)


@pytest.mark.django_db
def test_lok_024_manual_questions_are_private_and_filterable(client):
    owner = get_user_model().objects.create_user(
        username="historian", email="history@example.test", email_verified=True
    )
    create_profile(owner)
    sign_in(client, owner)
    manual = reverse("libraries:manual")
    data = {
        "kind": ItemKind.HISTORY,
        "subtype": "question",
        "title": "Who built it?",
        "year": 20,
    }
    assert (
        "end_year"
        in client.post(manual, {**data, "end_year": 10}).context["form"].errors
    )
    for _ in range(2):
        edit = client.post(manual, data)
        assert edit.status_code == 302
    saved = UserItem.objects.get(owner=owner)
    assert (
        client.post(
            edit.url,
            {
                "state": saved.state,
                "visibility": "private",
                "favourite": "on",
                "note": "Private clue",
            },
        ).status_code
        == 302
    )
    history = reverse("profiles:page", args=[owner.username, "history"])
    assert (
        b"Who built it?"
        in client.get(history, {"history_type": "question", "favourite": "on"}).content
    )
    assert (
        b"Who built it?" not in client.get(history, {"history_type": "event"}).content
    )
    outsider = get_user_model().objects.create_user(
        username="visitor", email="visitor@example.test", email_verified=True
    )
    sign_in(client, outsider)
    assert client.get(edit.url).status_code == 404
    assert client.get(history).status_code == 404
