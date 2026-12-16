import math
from hashlib import sha256

from django.conf import settings
from django.db import DatabaseError, connection, transaction
from django.db.models import F, Field, FloatField, Func, Subquery, TextField, Value
from django.db.models.functions import Cast, Concat

from apps.catalogue.services import public_items

from .models import CatalogueEmbedding

MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"  # pragma: allowlist secret
DIMENSIONS = 384
RESULT_LIMIT = 24
SQL_BUDGET_MS = 100


def canonical_text(item):
    return f"{item.title}\n{item.language}\n{item.description}"


def content_hash(text):
    return sha256(text.encode("utf-8")).hexdigest()


def current_embeddings():
    return CatalogueEmbedding.objects.filter(
        item__in=public_items(),
        model_revision=MODEL_REVISION,
        content_hash=Func(
            Concat(
                "item__title",
                Value("\n"),
                "item__language",
                Value("\n"),
                "item__description",
                output_field=TextField(),
            ),
            function="sha256",
            template="encode(%(function)s(convert_to(%(expressions)s, 'UTF8')), 'hex')",
            output_field=TextField(),
        ),
    )


def encode_item(item_id, encode):
    item = public_items().filter(pk=item_id).first()
    if item is None:
        return False
    text = canonical_text(item)
    version = content_hash(text)
    key = dict(item_id=item_id, model_revision=MODEL_REVISION, content_hash=version)
    if CatalogueEmbedding.objects.filter(**key).exists():
        return False
    coordinates = list(encode(f"passage: {text}"))
    if (
        len(coordinates) != DIMENSIONS
        or not all(map(math.isfinite, coordinates))
        or not any(coordinates)
    ):
        raise ValueError("Expected a finite, nonzero catalogue embedding.")
    with transaction.atomic():
        current = public_items().select_for_update().filter(pk=item_id).first()
        if current is None or canonical_text(current) != text:
            return False
        _, created = CatalogueEmbedding.objects.get_or_create(
            **key, defaults={"coordinates": coordinates}
        )
        return created


class Vector(Field):
    def db_type(self, connection):
        return f"vector({DIMENSIONS})"


class CosineDistance(Func):
    template = "(%(expressions)s)"
    arg_joiner = " <=> "
    output_field = FloatField()


def similar_items(seeds, library, *, kind=""):
    if not settings.LOKAM_SEMANTIC_ENABLED or not seeds:
        return []
    embeddings = current_embeddings()
    source = Subquery(
        embeddings.filter(item_id__in=seeds)
        .order_by("item_id")
        .values("coordinates")[:1]
    )
    candidates = embeddings.exclude(item_id__in=library.values("item_id"))
    if kind:
        candidates = candidates.filter(item__kind=kind)
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('statement_timeout')")
            previous = cursor.fetchone()[0]
            cursor.execute(
                "SELECT set_config('statement_timeout', %s, true)", [str(SQL_BUDGET_MS)]
            )
            results = list(
                candidates.annotate(
                    distance=CosineDistance(
                        Cast(F("coordinates"), Vector()), Cast(source, Vector())
                    )
                )
                .filter(distance__lt=1)
                .select_related("item")
                .order_by("distance", "item_id")[:RESULT_LIMIT]
            )
            cursor.execute(
                "SELECT set_config('statement_timeout', %s, true)", [previous]
            )
            return results
    except DatabaseError:
        return []
