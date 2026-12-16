import os

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction

from apps.catalogue.models import CatalogueItem, ItemKind
from apps.discovery.models import CatalogueEmbedding
from apps.discovery.semantic import MODEL_REVISION, encode_item
from apps.discovery.services import recommend
from apps.libraries.models import UserItem

VECTOR = [1.0, *([0.0] * 383)]


def catalogue(title, *, public=True):
    return CatalogueItem.objects.create(
        title=title, kind=ItemKind.BOOK, language="te", is_public=public
    )


@pytest.mark.django_db
def test_lok_043_versions_constraints_and_public_scope():
    item = catalogue("తెలుగు")
    private = catalogue("Private", public=False)
    encoded = []

    def encode(text):
        encoded.append(text)
        return VECTOR

    assert encode_item(item.pk, encode)
    assert not encode_item(item.pk, encode)
    assert not encode_item(private.pk, encode)
    assert encoded == ["passage: తెలుగు\nte\n"]
    item.description = "Updated catalogue description"
    item.save()
    assert encode_item(item.pk, encode)
    assert CatalogueEmbedding.objects.filter(item=item).count() == 2
    with pytest.raises(IntegrityError), transaction.atomic():
        CatalogueEmbedding.objects.create(
            item=item,
            model_revision=MODEL_REVISION,
            content_hash="bad",
            coordinates=[1],
        )


@pytest.mark.django_db
def test_lok_043_flag_and_fallback(settings):
    owner = get_user_model().objects.create_user(
        email="lexical@example.test", username="lexical"
    )
    seed = catalogue("Forest trails")
    target = catalogue("Forest trail guide")
    catalogue("Forest trail hidden edition", public=False)
    UserItem.objects.create(owner=owner, item=seed)
    assert recommend(owner) == []
    settings.LOKAM_SEMANTIC_ENABLED = True
    assert [(row.item, row.method) for row in recommend(owner)] == [(target, "lexical")]


@pytest.mark.django_db
@pytest.mark.skipif(
    os.environ.get("LOKAM_TEST_PGVECTOR") != "1",
    reason="Run against a local database with pgvector installed",
)
def test_lok_043_real_pgvector_and_stale_text(settings):
    with connection.cursor() as cursor:
        cursor.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        assert cursor.fetchone()
    settings.LOKAM_SEMANTIC_ENABLED = True
    owner = get_user_model().objects.create_user(
        email="semantic@example.test", username="semantic"
    )
    seed = catalogue("సాగరం")
    target = catalogue("Oceanographic atlas")
    retired = catalogue("Deep sea")
    for item in (seed, target, retired):
        assert encode_item(item.pk, lambda text: VECTOR)
    retired.is_public = False
    retired.save()
    UserItem.objects.create(owner=owner, item=seed)
    results = recommend(owner, kind=ItemKind.BOOK)
    assert [(row.item, row.method) for row in results] == [(target, "semantic")]
    assert results[0].score == pytest.approx(1)
    with connection.cursor() as cursor:
        cursor.execute("SHOW statement_timeout")
        original_timeout = cursor.fetchone()

    def delay_distance(execute, sql, params, many, context):
        if "<=>" in sql:
            execute("SELECT pg_sleep(0.3)", None, False, context)
        return execute(sql, params, many, context)

    with connection.execute_wrapper(delay_distance):
        assert recommend(owner) == []
    with connection.cursor() as cursor:
        cursor.execute("SHOW statement_timeout")
        assert cursor.fetchone() == original_timeout

    target.description = "Updated after precomputation"
    target.save()
    assert recommend(owner) == []
