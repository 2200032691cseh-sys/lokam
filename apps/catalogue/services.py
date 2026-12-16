from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Prefetch, Q

from .identifiers import Namespace, normalize_identifier
from .models import (
    CatalogueItem,
    CatalogueSource,
    ExternalIdentifier,
    ItemKind,
    ItemPersonRole,
    ItemTag,
    SourceProvider,
)

IDENTIFIER_KINDS = {
    Namespace.OPEN_LIBRARY_WORK: ItemKind.BOOK,
    Namespace.OPEN_LIBRARY_EDITION: ItemKind.BOOK_EDITION,
    Namespace.OPEN_LIBRARY_AUTHOR: ItemKind.PERSON,
    Namespace.ISBN: ItemKind.BOOK_EDITION,
    Namespace.TMDB_MOVIE: ItemKind.MOVIE,
    Namespace.TMDB_SHOW: ItemKind.SHOW,
    Namespace.TMDB_PERSON: ItemKind.PERSON,
    Namespace.TVMAZE_SHOW: ItemKind.SHOW,
    Namespace.TVMAZE_SEASON: ItemKind.SEASON,
    Namespace.TVMAZE_EPISODE: ItemKind.EPISODE,
    Namespace.TVMAZE_PERSON: ItemKind.PERSON,
    Namespace.TVMAZE_CHARACTER: ItemKind.CHARACTER,
    Namespace.MUSICBRAINZ_ARTIST: ItemKind.MUSIC_ARTIST,
    Namespace.MUSICBRAINZ_RELEASE: ItemKind.MUSIC_RELEASE,
    Namespace.MUSICBRAINZ_GROUP: ItemKind.MUSIC_ALBUM,
    Namespace.MUSICBRAINZ_RECORDING: ItemKind.MUSIC_RECORDING,
    Namespace.MUSICBRAINZ_WORK: ItemKind.MUSICAL_WORK,
}
SOURCE_HOSTS = {
    SourceProvider.OPEN_LIBRARY: {"openlibrary.org"},
    SourceProvider.TMDB: {"www.themoviedb.org"},
    SourceProvider.TVMAZE: {"www.tvmaze.com", "tvmaze.com"},
    SourceProvider.WIKIDATA: {"www.wikidata.org"},
    SourceProvider.MUSICBRAINZ: {"musicbrainz.org"},
    SourceProvider.WIKIMEDIA: {"commons.wikimedia.org", "en.wikipedia.org"},
}
PROVENANCE_FIELDS = {
    "title",
    "language",
    "year",
    "end_year",
    "subtype",
    "local_name",
    "coordinates",
    "ingredients",
    "flavours",
    "textures",
    "regional_tradition",
    "writing_system",
    "script_sample",
    "tradition_name",
    "scope_note",
    "overview",
    "summary",
    "resource_url",
    "feed_url",
    "suggestion",
    "aliases",
    "identifiers",
    "credits",
    "subjects",
    "description",
    "relationship",
    "image",
    "publisher",
    "format",
    "publication",
    "countries",
}


class IdentifierConflict(ValidationError):
    """Stable identifiers resolve to different canonical records."""


def resolve_exact(identifiers):
    keys = list(identifiers)
    if not keys:
        return None
    if len(keys) > 16:
        raise ValidationError("Supply at most 16 identifiers per lookup.")
    condition = Q()
    for namespace, value in keys:
        condition |= Q(
            namespace=namespace, value=normalize_identifier(namespace, value)
        )
    item_ids = list(
        ExternalIdentifier.objects.filter(condition, item__owner__isnull=True)
        .values_list("item_id", flat=True)
        .distinct()[:2]
    )
    if len(item_ids) > 1:
        raise IdentifierConflict(
            "These identifiers belong to different catalogue records."
        )
    if not item_ids:
        return None
    item = CatalogueItem.objects.select_related("merged_into").get(pk=item_ids[0])
    return item.merged_into or item


@transaction.atomic
def bind_identifier(item, namespace, value):
    item = CatalogueItem.objects.select_for_update().get(pk=item.pk)
    if item.merged_into_id:
        raise IdentifierConflict(
            "This record was merged. Resolve its identifiers again."
        )
    expected_kind = IDENTIFIER_KINDS.get(namespace)
    if item.owner_id is not None or (
        expected_kind is not None and item.kind != expected_kind
    ):
        raise ValidationError(
            "This identifier cannot be attached to the selected record."
        )
    identifier, _ = ExternalIdentifier.objects.get_or_create(
        namespace=namespace,
        value=normalize_identifier(namespace, value),
        defaults={"item": item},
    )
    if identifier.item_id != item.pk:
        raise IdentifierConflict("This identifier belongs to another catalogue record.")
    return identifier


@transaction.atomic
def record_source(
    item,
    *,
    provider,
    reference,
    revision,
    url,
    fields,
    licence="",
    show_credit=False,
    export_allowed=False,
):
    item = CatalogueItem.objects.select_for_update().get(pk=item.pk)
    if item.merged_into_id:
        raise ValidationError(
            "Resolve the merged catalogue record before recording its source."
        )
    source_url = urlsplit(url)
    hosts = SOURCE_HOSTS.get(provider)
    if (
        source_url.scheme != "https"
        or not source_url.hostname
        or source_url.username
        or source_url.password
        or source_url.query
        or (hosts is not None and source_url.hostname not in hosts)
        or provider not in SourceProvider.values
        or item.owner_id is not None
    ):
        raise ValidationError("Use an approved source reference on a shared record.")
    field_names = set(fields)
    if (
        not field_names
        or not field_names <= PROVENANCE_FIELDS
        or not revision
        or not reference
    ):
        raise ValidationError(
            "Record a revision, source reference and permitted fields."
        )
    if (show_credit or export_allowed) and not licence:
        raise ValidationError(
            "Record the rights or attribution basis before enabling reuse."
        )
    source, created = CatalogueSource.objects.select_for_update().get_or_create(
        item=item,
        provider=provider,
        reference=reference,
        revision=revision,
        defaults={
            "source_url": url,
            "fields": sorted(field_names),
            "licence": licence,
            "show_credit": show_credit,
            "export_allowed": export_allowed,
        },
    )
    if not created:
        if (
            source.source_url != url
            or source.licence != licence
            or source.export_allowed != export_allowed
        ):
            raise ValidationError(
                "Reusing a revision requires the same source and rights."
            )
        source.fields = sorted(set(source.fields) | field_names)
        source.show_credit = source.show_credit or show_credit
        source.save(update_fields=["fields", "show_credit"])
    return source


def public_items():
    return CatalogueItem.objects.filter(
        is_public=True, owner__isnull=True, merged_into__isnull=True
    )


def public_redirect_target(public_id):
    source = (
        CatalogueItem.objects.filter(
            public_id=public_id,
            owner__isnull=True,
            is_public=True,
            merged_into__in=public_items(),
        )
        .select_related("merged_into")
        .first()
    )
    return source.merged_into if source else None


def public_details():
    credits = ItemPersonRole.objects.select_related("person__item").filter(
        person__item__in=public_items()
    )
    return public_items().prefetch_related(
        Prefetch("credits", queryset=credits, to_attr="public_credits"),
        Prefetch(
            "tags", queryset=ItemTag.objects.select_related("term").order_by("term")
        ),
        "aliases",
        Prefetch(
            "sources",
            queryset=CatalogueSource.objects.filter(show_credit=True)[:8],
            to_attr="public_sources",
        ),
    )
