import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import (
    CatalogueItem,
    ItemKind,
    ItemPersonRole,
    ItemTag,
    Person,
    Predicate,
    SourceProvider,
    VocabularyTerm,
)
from apps.catalogue.relationships import record_edge, verify_edge
from apps.catalogue.services import record_source
from apps.core.policies import Visibility
from apps.libraries.models import UserItem
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


@pytest.mark.django_db
def test_lok_037_counts_distinct_eligible_saves_and_current_origin_access(client):
    owner = get_user_model().objects.create_user(
        username="statistician", email="statistician@example.test", email_verified=True
    )
    profile = create_profile(owner)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    for key in (PageKey.BOOKS, PageKey.MOVIES, PageKey.STATISTICS):
        update_page(owner, key, enabled=True, visibility=Visibility.PUBLIC)
    book = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="Book example", is_public=True
    )
    movie = CatalogueItem.objects.create(
        kind=ItemKind.MOVIE, title="Film example", is_public=True
    )
    period = CatalogueItem.objects.create(
        kind=ItemKind.HISTORY, owner=owner, subtype="period", title="Private period"
    )
    for item in (book, movie):
        UserItem.objects.create(
            owner=owner, item=item, favourite=True, visibility=Visibility.PUBLIC
        )
    UserItem.objects.create(owner=owner, item=period)
    for kind, label in (("genre", "Drama"), ("theme", "Travel"), ("tag", "Bridges")):
        term = VocabularyTerm.objects.create(kind=kind, label=label)
        for item in (book, movie):
            ItemTag.objects.create(item=item, term=term)
    creator = Person.objects.create(
        item=CatalogueItem.objects.create(
            kind=ItemKind.PERSON, title="Public creator", is_public=True
        )
    )
    for role in ("writer", "author"):
        ItemPersonRole.objects.create(item=book, person=creator, role=role)
    source = record_source(
        movie,
        provider=SourceProvider.MANUAL,
        reference="adaptation",
        revision="1",
        url="https://example.org",
        fields={"relationship"},
        licence="Citation only",
        show_credit=True,
    )
    edge = record_edge(
        movie, Predicate.ADAPTED_FROM, book, source=source, statement_id="adaptation"
    )
    verify_edge(edge.pk)
    url = reverse("profiles:page", args=[owner.username, PageKey.STATISTICS])

    def sections(**query):
        response = client.get(url, query)
        assert response.status_code == 200
        return {
            section["title"]: dict(section["rows"])
            for section in response.context["statistics"]
        }

    public = sections()
    assert public["Genres"] == {"Drama": 2}
    assert public["Favourite themes"] == {"Travel": 2}
    assert public["Recurring subjects"] == {"Bridges": 2}
    assert public["Creators and contributors"] == {"Public creator": 1}
    assert list(public["Cross-domain connections"].values()) == [1]
    assert "Historical periods" not in public
    update_page(owner, PageKey.BOOKS, enabled=False, visibility=Visibility.PUBLIC)
    revoked = sections()
    assert revoked["Genres"] == {"Drama": 1}
    assert (
        "Recurring subjects" not in revoked
        and "Cross-domain connections" not in revoked
    )
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    assert sections()["Historical periods"] == {"Private period": 1}
    assert "Historical periods" not in sections(preview="public")
