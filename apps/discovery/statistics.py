from django.db.models import Count, F
from django.db.models.functions import Greatest, Least

from apps.catalogue.models import ItemKind, ItemPersonRole, ItemTag, VocabularyTerm
from apps.catalogue.relationships import supported_public_edges
from apps.catalogue.services import public_items
from apps.core.policies import viewer_owns
from apps.libraries.services import profile_saves, visible_origin_items

KIND_LABELS = dict(ItemKind.choices)
LIMIT = 12


def _counts(rows, label, identity, *, measure="pk"):
    grouped = (
        rows.order_by()
        .values(identity, label)
        .annotate(total=Count(measure, distinct=True))
        .order_by("-total", label, identity)[:LIMIT]
    )
    return [(row[label], row["total"]) for row in grouped]


def _section(title, description, rows):
    return {"title": title, "description": description, "rows": rows}


def interest_statistics(profile, viewer):
    saves = profile_saves(profile, viewer)
    if not viewer_owns(viewer, profile.user_id):
        saves = saves.filter(visible_origin_items(profile, viewer))
    item_ids = saves.values("item_id")
    tags = ItemTag.objects.filter(item_id__in=item_ids)
    kinds = (
        saves.values("item__kind")
        .annotate(total=Count("pk"))
        .order_by("-total", "item__kind")
    )
    kind_counts = [(KIND_LABELS[row["item__kind"]], row["total"]) for row in kinds]
    if not kind_counts:
        return []
    sections = [
        _section(
            "Saved interests by type",
            "Each count is the number of visible saves of that type.",
            kind_counts,
        ),
    ]
    for title, description, vocabulary, source in (
        (
            "Genres",
            "Visible saves tagged with each catalogue genre.",
            VocabularyTerm.Kind.GENRE,
            tags,
        ),
        (
            "Favourite themes",
            "Visible favourites tagged with each catalogue theme.",
            VocabularyTerm.Kind.THEME,
            tags.filter(item_id__in=saves.filter(favourite=True).values("item_id")),
        ),
        (
            "Recurring subjects",
            "Catalogue subject tags on at least two visible saves.",
            VocabularyTerm.Kind.TAG,
            tags.filter(
                term_id__in=tags.values("term_id")
                .annotate(uses=Count("item_id", distinct=True))
                .filter(uses__gt=1)
                .values("term_id")
            ),
        ),
    ):
        sections.append(
            _section(
                title,
                description,
                _counts(
                    source.filter(term__kind=vocabulary),
                    "term__label",
                    "term_id",
                    measure="item_id",
                ),
            )
        )
    for title, description, kind, filters in (
        (
            "Historical periods",
            "Visible saves explicitly classified as historical periods.",
            ItemKind.HISTORY,
            {"item__subtype": "period"},
        ),
        (
            "Cultural interests",
            "Visible saves of cultural subjects.",
            ItemKind.CULTURE,
            {},
        ),
        ("Geographic interests", "Visible saves of destinations.", ItemKind.PLACE, {}),
        (
            "Language interests",
            "Visible saves of languages and linguistic subjects.",
            ItemKind.LANGUAGE,
            {},
        ),
    ):
        hits = saves.filter(item__kind=kind, **filters)
        sections.append(
            _section(title, description, _counts(hits, "item__title", "item_id"))
        )
    credits = ItemPersonRole.objects.filter(
        item_id__in=item_ids, person__item__in=public_items()
    )
    sections.append(
        _section(
            "Creators and contributors",
            "Distinct visible saves credited to each public person.",
            _counts(credits, "person__item__title", "person_id", measure="item_id"),
        )
    )
    edges = (
        supported_public_edges()
        .filter(subject_id__in=item_ids, object_id__in=item_ids)
        .exclude(subject__kind=F("object__kind"))
        .annotate(
            first_kind=Least("subject__kind", "object__kind"),
            second_kind=Greatest("subject__kind", "object__kind"),
        )
        .values("first_kind", "second_kind")
        .annotate(total=Count("pk", distinct=True))
        .order_by("-total", "first_kind", "second_kind")[:LIMIT]
    )
    sections.append(
        _section(
            "Cross-domain connections",
            "Reviewed public relationships between two of the visible saves.",
            [
                (
                    f"{KIND_LABELS[row['first_kind']]} and {KIND_LABELS[row['second_kind']]}",
                    row["total"],
                )
                for row in edges
            ],
        )
    )
    return [section for section in sections if section["rows"]]
