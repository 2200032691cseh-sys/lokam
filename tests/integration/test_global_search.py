import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.identifiers import Namespace
from apps.catalogue.models import (
    CatalogueAlias,
    CatalogueItem,
    ItemKind,
    ItemPersonRole,
    ItemTag,
    Person,
    VocabularyTerm,
)
from apps.catalogue.services import bind_identifier
from apps.collections.models import Collection
from apps.core.policies import Visibility
from apps.libraries.services import save_item
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page
from apps.search.services import search_rows


@pytest.mark.django_db
def test_lok_040_first_catalogue_page_fetches_exact_count_with_results(
    client, django_assert_num_queries
):
    titles = [f"River guide {index:02}" for index in range(25)]
    CatalogueItem.objects.bulk_create(
        [
            CatalogueItem(
                kind=ItemKind.BOOK, title=title, title_key=title.lower(), is_public=True
            )
            for title in titles
        ]
    )
    path = reverse("search:index")
    params = {"query": "River guide", "scope": "catalogue"}
    for page_params in (params, {**params, "page": "1"}):
        with django_assert_num_queries(1):
            page = client.get(path, page_params).context["page_obj"]
        assert page.paginator.count == 25
        assert page.has_next()
        assert [row.title for row in page] == titles[:24]

    second = client.get(path, {**params, "page": "2"}).context["page_obj"]
    assert [row.title for row in second] == titles[24:]
    assert second.paginator.count == 25
    with django_assert_num_queries(1):
        empty = client.get(path, {**params, "query": "No matching result"}).context[
            "page_obj"
        ]
    assert not list(empty)
    assert empty.paginator.count == 0


@pytest.mark.django_db
def test_lok_040_unicode_partial_token_typo_and_exact_identifier_search(client):
    item = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="The Mountain Garden", is_public=True
    )
    CatalogueAlias.objects.create(item=item, title="తెలుగు బాట", language="te")
    creator = Person.objects.create(
        item=CatalogueItem.objects.create(
            kind=ItemKind.PERSON, title="Alice Rain", is_public=True
        )
    )
    ItemPersonRole.objects.create(item=item, person=creator, role="author")
    tag = VocabularyTerm.objects.create(kind="genre", label="Quiet fiction")
    ItemTag.objects.create(item=item, term=tag)
    bind_identifier(item, Namespace.OPEN_LIBRARY_WORK, "OL202W")
    path = reverse("search:index")
    for query in (
        "mount",
        "garden mountain",
        "mountan garden",
        "తెలుగు",
        "బాట",
        "Alice Rain",
        "Quiet fiction",
        "OL202W",
    ):
        result = client.get(path, {"query": query, "kind": ItemKind.BOOK})
        assert result.status_code == 200
        assert list(result.context["page_obj"]) == [item], query
    assert (
        client.get(path, {"query": "OL202W", "kind": ItemKind.MOVIE})
        .context["page_obj"]
        .paginator.count
        == 0
    )


@pytest.mark.django_db
def test_lok_040_authorizes_results_counts_and_suggestions_before_ranking(client):
    owner = get_user_model().objects.create_user(
        username="publicreader", email="reader@example.test", email_verified=True
    )
    stranger = get_user_model().objects.create_user(
        username="hiddenreader", email="hidden@example.test", email_verified=True
    )
    profile = create_profile(owner)
    create_profile(stranger)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(owner, PageKey.HOME, enabled=True, visibility=Visibility.PUBLIC)
    update_page(owner, PageKey.COLLECTIONS, enabled=True, visibility=Visibility.PUBLIC)
    Collection.objects.create(
        owner=owner,
        title="Shared reading shelf",
        scope=Collection.Scope.GENERAL,
        visibility=Visibility.PUBLIC,
    )
    Collection.objects.create(
        owner=owner, title="Private reading shelf", scope=Collection.Scope.GENERAL
    )
    own = CatalogueItem.objects.create(
        owner=owner, kind=ItemKind.BOOK, title="Private catalogue note"
    )
    save_item(owner, own)
    path, suggest = reverse("search:index"), reverse("search:suggest")
    assert client.get(suggest, {"query": "reader", "scope": "profiles"}).json()[
        "suggestions"
    ] == [owner.username]
    assert client.get(
        suggest, {"query": "reading shelf", "scope": "collections"}
    ).json()["suggestions"] == ["Shared reading shelf"]
    assert (
        client.get(suggest, {"query": "Private catalogue", "scope": "library"}).json()[
            "suggestions"
        ]
        == []
    )
    result = client.get(path, {"query": "reading shelf", "scope": "collections"})
    assert (
        result.context["page_obj"].paginator.count == 1
        and "no-store" in result.headers["Cache-Control"]
    )
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    params = {"query": "Private catalogue", "scope": "library"}
    assert client.get(suggest, params).json()["suggestions"] == [own.title]
    assert client.get(path, params).context["page_obj"].paginator.count == 1
    assert (
        client.get(suggest, {**params, "scope": "catalogue"}).json()["suggestions"]
        == []
    )
    client.force_login(stranger)
    session = client.session
    session[SESSION_GENERATION_KEY] = stranger.session_generation
    session.save()
    assert client.get(suggest, params).json()["suggestions"] == []
    update_page(owner, PageKey.COLLECTIONS, enabled=False, visibility=Visibility.PUBLIC)
    assert (
        client.get(suggest, {"query": "reading shelf", "scope": "collections"}).json()[
            "suggestions"
        ]
        == []
    )


@pytest.mark.django_db
def test_lok_040_global_title_query_can_use_postgresql_indexes():
    CatalogueItem.objects.bulk_create(
        CatalogueItem(
            kind=ItemKind.BOOK,
            title=f"Common example {number}",
            title_key=f"common example {number}",
            is_public=True,
        )
        for number in range(20000)
    )
    CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="Mountain Garden", is_public=True
    )
    with connection.cursor() as cursor:
        cursor.execute("SELECT gin_clean_pending_list('catalogue_title_trgm_idx')")
        cursor.execute("SELECT gin_clean_pending_list('catalogue_title_fts_idx')")
        cursor.execute("ANALYZE catalogue_catalogueitem")
    plan = search_rows(
        AnonymousUser(), scope="catalogue", query="mountain garden"
    ).explain()
    assert "catalogue_title_trgm_idx" in plan, plan
    assert "catalogue_title_fts_idx" in plan, plan
