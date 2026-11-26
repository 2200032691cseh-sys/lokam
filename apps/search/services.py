from django.contrib.auth.models import AnonymousUser
from django.contrib.postgres.search import SearchQuery, SearchVector
from django.core.exceptions import ValidationError
from django.db.models import Case, IntegerField, OuterRef, Q, Subquery, Value, When

from apps.catalogue.identifiers import Namespace, normalize_identifier
from apps.catalogue.models import (
    CatalogueAlias,
    ExternalIdentifier,
    ItemPersonRole,
    ItemTag,
    normalize_name,
)
from apps.catalogue.services import public_items
from apps.collections.services import shared_collections
from apps.core.policies import unblocked_filter
from apps.libraries.services import available_items
from apps.profiles.services import public_home_profiles


def _key_matches(field, key):
    if len(key) < 3:
        return Q(**{f"{field}__startswith": key})
    return Q(**{f"{field}__contains": key}) | Q(**{f"{field}__trigram_similar": key})


def _identifier_matches(query):
    matches = Q(pk__in=[])
    for namespace in Namespace:
        try:
            value = normalize_identifier(namespace, query)
        except ValidationError:
            continue
        matches |= Q(namespace=namespace, value=value)
    return ExternalIdentifier.objects.filter(matches).order_by().values("item_id")


def _catalogue_matches(rows, query):
    key = normalize_name(query)
    search = SearchQuery(key, config="simple")
    rows = rows.order_by().alias(
        title_vector=SearchVector("title_key", config="simple")
    )
    identified = Q(pk__in=_identifier_matches(query))
    if len(key) >= 3:
        title = Q(title_key__contains=key)
        similar_titles = rows.filter(title_key__trigram_similar=key)
    else:
        title = Q(title_key__startswith=key)
        similar_titles = rows.none()
    token_match = Q(title_vector=search)
    aliases = CatalogueAlias.objects.filter(_key_matches("title_key", key)).order_by()
    creators = (
        public_items().filter(_key_matches("title_key", key)).order_by().values("pk")
    )
    credits = (
        ItemPersonRole.objects.filter(person__item_id__in=creators)
        .order_by()
        .values("item_id")
    )
    subjects = (
        ItemTag.objects.filter(_key_matches("term__key", key))
        .order_by()
        .values("item_id")
    )
    candidate_ids = (
        rows.filter(title)
        .values("pk")
        .union(
            similar_titles.values("pk"),
            rows.filter(identified).values("pk"),
            rows.filter(token_match).values("pk"),
            rows.filter(pk__in=aliases.values("item_id")).values("pk"),
            rows.filter(pk__in=credits).values("pk"),
            rows.filter(pk__in=subjects).values("pk"),
        )
    )
    return (
        rows.filter(pk__in=candidate_ids)
        .annotate(
            match_rank=Case(
                When(identified, then=Value(6)),
                When(title_key=key, then=Value(5)),
                When(
                    pk__in=aliases.filter(title_key=key).values("item_id"),
                    then=Value(4),
                ),
                When(title_key__startswith=key, then=Value(3)),
                When(token_match, then=Value(2)),
                When(title_key__contains=key, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        )
        .order_by("-match_rank", "title_key", "pk")
    )


def search_rows(viewer, *, scope, query, kind=""):
    if scope == "profiles":
        return (
            public_home_profiles()
            .filter(
                unblocked_filter(viewer, "user_id"),
                user__username__icontains=normalize_name(query),
            )
            .order_by("user__username", "pk")
        )
    if scope == "collections":
        return (
            shared_collections(AnonymousUser())
            .filter(unblocked_filter(viewer, "owner_id"), title__icontains=query)
            .select_related("owner")
            .order_by("title", "pk")
        )
    rows = public_items()
    if scope == "library":
        if not viewer.is_authenticated:
            return rows.none()
        saves = viewer.saved_items.order_by()
        rows = (
            available_items(viewer)
            .filter(pk__in=saves.values("item_id"))
            .annotate(
                saved_id=Subquery(
                    saves.filter(item_id=OuterRef("pk")).values("public_id")[:1]
                )
            )
        )
    if kind:
        rows = rows.filter(kind=kind)
    return _catalogue_matches(rows, query)
