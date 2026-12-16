from statistics import mean
from time import perf_counter

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.catalogue.models import (
    CatalogueItem,
    ItemKind,
    ItemTag,
    Predicate,
    SourceProvider,
    VocabularyTerm,
)
from apps.catalogue.relationships import record_edge, verify_edge
from apps.catalogue.services import record_source
from apps.discovery.models import RecommendationFeedback
from apps.discovery.services import recommend
from apps.libraries.models import UserItem


@pytest.mark.django_db
def test_lok_048_labelled_discovery_evaluation(settings, capsys):
    settings.LOKAM_TMDB_SUGGESTIONS_ENABLED = False
    settings.LOKAM_SEMANTIC_ENABLED = False
    users = get_user_model()
    sparse, diverse, conflicted, empty = [
        users.objects.create_user(username=name, email=f"{name}@example.test")
        for name in ("sparse", "diverse", "conflicted", "empty")
    ]

    def public(title, kind):
        return CatalogueItem.objects.create(title=title, kind=kind, is_public=True)

    book = public("Godavari stories", ItemKind.BOOK)
    film = public("గోదావరి", ItemKind.MOVIE)
    place = public("Godavari delta", ItemKind.PLACE)
    reading = public("River stories", ItemKind.BOOK)
    ambiguous = public("గోదావరి", ItemKind.MOVIE)
    explorer = public("History of coastal settlements", ItemKind.HISTORY)
    private = CatalogueItem.objects.create(
        owner=diverse, title="Private reading note", kind=ItemKind.BOOK
    )
    river = VocabularyTerm.objects.create(kind="theme", label="నది")
    for item in (book, place, reading, private):
        ItemTag.objects.create(item=item, term=river)

    def source(item, fields):
        return record_source(
            item,
            provider=SourceProvider.MANUAL,
            reference="fixture",
            revision="1",
            url="https://example.test/source",
            fields=fields,
            licence="Synthetic citation",
            show_credit=True,
        )

    for item in (film, ambiguous):
        edge = record_edge(
            item,
            Predicate.ADAPTED_FROM,
            book,
            source=source(item, {"relationship"}),
            statement_id="adaptation",
        )
        if item == film:
            verify_edge(edge.pk)
    source(explorer, {"title"})
    for user in (sparse, diverse, conflicted):
        UserItem.objects.create(owner=user, item=book, favourite=True)
    UserItem.objects.create(owner=diverse, item=place)
    UserItem.objects.create(owner=diverse, item=private)
    RecommendationFeedback.objects.create(
        user=conflicted, candidate=film, action="dismiss"
    )
    examples = [
        (sparse, {film.pk, place.pk, reading.pk}),
        (diverse, {film.pk, reading.pk}),
        (conflicted, {place.pk, reading.pk}),
        (empty, set()),
    ]
    recalls, precisions, kinds, costs, queries = [], [], [], [], []
    seen = set()
    novel = 0
    for member, relevant in examples:
        started = perf_counter()
        with CaptureQueriesContext(connection) as captured:
            rows = recommend(member)
        costs.append((perf_counter() - started) * 1000)
        queries.append(len(captured))
        ids = [row.item.pk for row in rows]
        assert len(ids) == len(set(ids))
        assert not {private.pk, ambiguous.pk}.intersection(ids)
        assert all(row.item.is_public and row.item.owner_id is None for row in rows)
        assert all(
            row.item == film and row.citations[0].predicate == "Adapted from"
            for row in rows
            if row.method == "relationship"
        )
        if relevant:
            top = set(ids[:3])
            recalls.append(len(top & relevant) / len(relevant))
            precisions.append(len(top & relevant) / 3)
            kinds.append(len({row.item.kind for row in rows}))
            novel += sum(row.method == "exploration" for row in rows)
        else:
            assert not rows
        seen.update(ids)
    coverage = len(seen) / 6
    assert mean(recalls) >= 0.85
    assert mean(precisions) >= 0.65
    assert mean(kinds) >= 2
    assert coverage >= 0.60
    assert novel == 3
    assert max(queries) <= 20
    with capsys.disabled():
        print(
            f"LOK-048 precision@3={mean(precisions):.3f} recall@3={mean(recalls):.3f} "
            f"mean_kinds={mean(kinds):.2f} coverage={coverage:.3f} "
            f"exploratory={novel} max_queries={max(queries)} max_ms={max(costs):.1f}"
        )
