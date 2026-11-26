import hashlib

from django.db import transaction

from apps.catalogue.identifiers import Namespace
from apps.catalogue.models import (
    Book,
    CatalogueItem,
    HistoricalEntity,
    ItemKind,
    ItemPersonRole,
    ItemTag,
    Movie,
    Person,
    Place,
    SourceProvider,
    TVShow,
    VocabularyTerm,
    normalize_name,
)
from apps.catalogue.services import (
    IdentifierConflict,
    bind_identifier,
    record_source,
    resolve_exact,
)
from apps.jobs.services import enqueue

from .musicbrainz import LICENSE, MUSIC_MODELS

ATTRIBUTION = {
    SourceProvider.OPEN_LIBRARY: "Open Library catalogue metadata",
    SourceProvider.WIKIDATA: "CC0 structured data",
    SourceProvider.MUSICBRAINZ: LICENSE,
}


@transaction.atomic
def _attach_author(work, name, identifier, position):
    item = resolve_exact([(Namespace.OPEN_LIBRARY_AUTHOR, identifier)])
    if item is None:
        item = CatalogueItem.objects.create(
            kind=ItemKind.PERSON, title=name, is_public=True
        )
        bind_identifier(item, Namespace.OPEN_LIBRARY_AUTHOR, identifier)
    if item.kind != ItemKind.PERSON:
        raise IdentifierConflict(
            "An author identifier belongs to a different record type."
        )
    person, _ = Person.objects.get_or_create(item=item)
    ItemPersonRole.objects.get_or_create(
        item=work,
        person=person,
        role=ItemPersonRole.Role.AUTHOR,
        defaults={"position": position},
    )
    record_source(
        item,
        provider=SourceProvider.OPEN_LIBRARY,
        reference=identifier,
        revision=hashlib.sha256(name.encode()).hexdigest(),
        url=f"https://openlibrary.org/authors/{identifier}",
        fields={"title", "identifiers"},
        licence=ATTRIBUTION[SourceProvider.OPEN_LIBRARY],
        show_credit=True,
    )


@transaction.atomic
def _persist(candidate):
    item = resolve_exact([(candidate.namespace, candidate.identifier)])
    if item is None:
        item = CatalogueItem.objects.create(
            kind=candidate.kind,
            title=candidate.title,
            year=candidate.year,
            subtype=candidate.subtype,
            is_public=True,
        )
        bind_identifier(item, candidate.namespace, candidate.identifier)
    elif item.kind != candidate.kind:
        raise IdentifierConflict(
            "The provider identifier has an incompatible catalogue type."
        )
    values = (
        candidate.title,
        candidate.year,
        tuple(tuple(pair) for pair in candidate.authors),
        tuple(candidate.subjects),
    )
    if candidate.subtype or candidate.end_year is not None:
        values += (candidate.subtype, candidate.end_year)
    if item.kind == ItemKind.PLACE:
        values += (candidate.latitude, candidate.longitude)
    revision = candidate.revision or hashlib.sha256(repr(values).encode()).hexdigest()
    fields = ["title", "identifiers"]
    if candidate.year is not None:
        fields.append("year")
    if candidate.subtype and candidate.subtype == item.subtype:
        fields.append("subtype")
    if item.kind == ItemKind.HISTORY:
        history, _ = HistoricalEntity.objects.get_or_create(
            item=item,
            defaults={"start_year": candidate.year, "end_year": candidate.end_year},
        )
        if candidate.end_year is not None and candidate.end_year == history.end_year:
            fields.append("end_year")
    if item.kind == ItemKind.PLACE:
        place, _ = Place.objects.get_or_create(
            item=item,
            defaults={"latitude": candidate.latitude, "longitude": candidate.longitude},
        )
        if (
            place.latitude is not None
            and float(place.latitude) == candidate.latitude
            and float(place.longitude) == candidate.longitude
        ):
            fields.append("coordinates")
    if candidate.provider == SourceProvider.OPEN_LIBRARY and item.kind == ItemKind.BOOK:
        Book.objects.get_or_create(item=item)
        for position, (name, identifier) in enumerate(candidate.authors):
            try:
                _attach_author(item, name, identifier, position)
            except IdentifierConflict:
                continue
            if "credits" not in fields:
                fields.append("credits")
        for label in candidate.subjects:
            term, _ = VocabularyTerm.objects.get_or_create(
                kind=VocabularyTerm.Kind.TAG,
                key=normalize_name(label),
                defaults={"label": label},
            )
            ItemTag.objects.get_or_create(item=item, term=term)
        if candidate.subjects:
            fields.append("subjects")
        if item.is_public:
            enqueue("enrich-book", item.pk, f"enrich-book:{item.pk}")
    if candidate.provider == SourceProvider.WIKIDATA and item.kind == ItemKind.MOVIE:
        Movie.objects.get_or_create(item=item)
        if item.is_public:
            enqueue("enrich-screen", item.pk, f"enrich-screen:{item.pk}")
    if candidate.provider == SourceProvider.WIKIDATA and item.kind == ItemKind.SHOW:
        TVShow.objects.get_or_create(item=item)
        if item.is_public:
            enqueue("enrich-tv", item.pk, f"enrich-tv:{item.pk}")
    if candidate.provider == SourceProvider.MUSICBRAINZ and item.kind in MUSIC_MODELS:
        MUSIC_MODELS[item.kind].objects.get_or_create(item=item)
        if item.is_public:
            enqueue("enrich-music", item.pk, f"enrich-music:{item.pk}")
    record_source(
        item,
        provider=candidate.provider,
        reference=candidate.identifier,
        revision=revision,
        url=candidate.source_url,
        fields=fields,
        licence=ATTRIBUTION[candidate.provider],
        show_credit=True,
    )
    return item


def import_candidate(candidate):
    try:
        return _persist(candidate)
    except IdentifierConflict:
        # Another process may have bound the ID while this transaction inserted its item.
        return _persist(candidate)
