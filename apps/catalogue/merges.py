from collections import defaultdict

from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Case, Exists, IntegerField, OuterRef, Q, Value, When

from apps.jobs.models import BackgroundJob

from .models import (
    CatalogueAlias,
    CatalogueItem,
    CatalogueMergeAudit,
    CatalogueRelationship,
    ItemPersonRole,
    ItemTag,
    TVSeason,
)
from .services import public_items

CATALOGUE_JOBS = {"enrich-book", "enrich-screen", "enrich-tv", "enrich-music"}


class MergeConflict(ValidationError):
    pass


def suggest_duplicates(item):
    aliases = list(item.aliases.order_by("pk").values_list("title_key", flat=True)[:24])
    names = [item.title_key, *aliases]
    creator_ids = item.credits.order_by().values("person_id")
    title_match = Q(title_key__in=names) | Q(
        Exists(
            CatalogueAlias.objects.filter(item_id=OuterRef("pk"), title_key__in=names)
        )
    )
    creator_match = Q(
        Exists(
            ItemPersonRole.objects.filter(
                item_id=OuterRef("pk"), person_id__in=creator_ids
            )
        )
    )
    return (
        public_items()
        .filter(kind=item.kind)
        .exclude(pk=item.pk)
        .filter(title_match | creator_match)
        .annotate(
            evidence_score=Case(
                When(title_match, then=Value(4)),
                default=Value(0),
                output_field=IntegerField(),
            )
            + Case(When(creator_match, then=Value(2)), default=Value(0))
            + Case(
                When(Q(year=item.year) & Q(year__isnull=False), then=Value(1)),
                default=Value(0),
            )
        )
        .order_by("-evidence_score", "title_key", "pk")[:24]
    )


def _copy_compatible_fields(source, target, excluded):
    updates = {}
    for field in source._meta.concrete_fields:
        if field.primary_key or field.name in excluded:
            continue
        old = getattr(source, field.attname)
        current = getattr(target, field.attname)
        if old == current or old is None or old == "":
            continue
        if current is None or current == "":
            updates[field.attname] = old
        else:
            raise MergeConflict(
                f"Conflicting {source._meta.verbose_name} metadata requires review."
            )
    if updates:
        type(target).objects.filter(pk=target.pk).update(**updates)


def _move_memberships(relation, source, target):
    field = relation.field
    through = field.remote_field.through
    if not through._meta.auto_created:
        raise MergeConflict("A custom membership requires explicit review.")
    reference = field.m2m_reverse_field_name()
    member = field.m2m_field_name()
    old_rows = through.objects.filter(**{reference: source.pk})
    for member_id in old_rows.values_list(member, flat=True).order_by("pk"):
        through.objects.get_or_create(**{reference: target.pk, member: member_id})
    old_rows.delete()


def _move_references(source, target, *, skip=()):
    """Repoint owned reverse relations while leaving uniqueness checks active."""
    for relation in source._meta.related_objects:
        model = relation.related_model
        name = relation.field.name
        if (model, name) in skip:
            continue
        if relation.many_to_many:
            _move_memberships(relation, source, target)
            continue
        rows = model.objects.filter(**{name: source.pk})
        if relation.one_to_one:
            old = rows.first()
            if old is None:
                continue
            existing = model.objects.filter(**{name: target.pk}).first()
            if existing is not None:
                _coalesce(old, existing, {name})
                continue
        rows.update(**{name: target.pk})


def _coalesce(source, target, excluded):
    if any(getattr(source, field.name).exists() for field in source._meta.many_to_many):
        raise MergeConflict("Overlapping structured annotations require review.")
    _copy_compatible_fields(source, target, excluded)
    _move_references(source, target)
    if isinstance(source, TVSeason):
        _move_jobs(source.pk, target.pk, {"enrich-tv-season"})
    source.delete()


def _move_group(rows, target_rows, key_fields, reference, target_pk):
    for row in rows.order_by("pk"):
        key = {name: getattr(row, name) for name in key_fields}
        existing = target_rows.filter(**key).first()
        if existing is None:
            type(row).objects.filter(pk=row.pk).update(**{reference: target_pk})
        else:
            _coalesce(row, existing, {reference})


def _check_identifiers(source, target):
    def by_namespace(item):
        namespaces = defaultdict(set)
        for namespace, value in item.external_ids.values_list("namespace", "value"):
            namespaces[namespace].add(value)
        return namespaces

    old, new = by_namespace(source), by_namespace(target)
    if old.keys() & new.keys():
        raise MergeConflict(
            "Conflicting identifiers in the same namespace require review."
        )


def _move_edges(source, target):
    edges = CatalogueRelationship.objects.filter(
        Q(subject=source) | Q(object=source)
    ).order_by("pk")
    for edge in edges:
        subject = target.pk if edge.subject_id == source.pk else edge.subject_id
        object_id = target.pk if edge.object_id == source.pk else edge.object_id
        if subject == object_id:
            raise MergeConflict("A relationship would point to its own record.")
        existing = CatalogueRelationship.objects.filter(
            subject_id=subject, object_id=object_id, predicate=edge.predicate
        ).first()
        if existing is None:
            CatalogueRelationship.objects.filter(pk=edge.pk).update(
                subject_id=subject, object_id=object_id
            )
            continue
        _move_group(
            edge.evidence,
            existing.evidence,
            ("source_id", "statement_id"),
            "edge",
            existing.pk,
        )
        reviews = [
            value
            for value in (edge.verified_at, existing.verified_at)
            if value is not None
        ]
        if reviews:
            CatalogueRelationship.objects.filter(pk=existing.pk).update(
                verified_at=max(reviews)
            )
        edge.delete()


def _move_jobs(source_id, target_id, kinds):
    rows = list(
        BackgroundJob.objects.select_for_update()
        .filter(
            owner__isnull=True,
            object_id__in=(source_id, target_id),
            kind__in=kinds,
        )
        .order_by("pk")
    )
    state = BackgroundJob.State
    if any(job.state == state.RUNNING for job in rows):
        raise MergeConflict("Wait for active catalogue enrichment to finish.")
    target_jobs = {job.kind for job in rows if job.object_id == target_id}
    for job in rows:
        if job.object_id != source_id or job.state != state.READY:
            continue
        if job.kind in target_jobs:
            BackgroundJob.objects.filter(pk=job.pk).update(state=state.CANCELLED)
        else:
            BackgroundJob.objects.filter(pk=job.pk).update(
                object_id=target_id, dedup_key=f"{job.kind}:{target_id}"
            )


def merge_public_items(source_id, target_id, *, operator, apply=False):
    if not (operator.is_active and operator.is_staff):
        raise MergeConflict("An active staff account is required.")
    if source_id == target_id:
        raise MergeConflict("Select two different records.")
    try:
        with transaction.atomic():
            rows = {
                item.public_id: item
                for item in CatalogueItem.objects.select_for_update()
                .filter(public_id__in=(source_id, target_id))
                .order_by("pk")
            }
            source, target = rows.get(source_id), rows.get(target_id)
            if (
                source is None
                or target is None
                or source.owner_id
                or target.owner_id
                or not source.is_public
                or not target.is_public
                or target.merged_into_id
                or source.kind != target.kind
            ):
                raise MergeConflict(
                    "Select two public catalogue records of the same kind."
                )
            if source.merged_into_id == target.pk:
                return target
            if source.merged_into_id:
                raise MergeConflict(
                    "This source was already merged into a different record."
                )
            _check_identifiers(source, target)
            _copy_compatible_fields(
                source, target, {"public_id", "title", "title_key", "merged_into"}
            )
            _move_jobs(source.pk, target.pk, CATALOGUE_JOBS)
            _move_group(
                source.aliases,
                target.aliases,
                ("title_key", "language"),
                "item",
                target.pk,
            )
            _move_group(source.tags, target.tags, ("term_id",), "item", target.pk)
            user_item = apps.get_model("libraries", "UserItem")
            _move_group(
                user_item.objects.filter(item=source),
                user_item.objects.filter(item=target),
                ("owner_id",),
                "item",
                target.pk,
            )
            _move_edges(source, target)
            _move_references(
                source,
                target,
                skip={
                    (CatalogueAlias, "item"),
                    (ItemTag, "item"),
                    (user_item, "item"),
                    (CatalogueRelationship, "subject"),
                    (CatalogueRelationship, "object"),
                    (CatalogueMergeAudit, "source"),
                    (CatalogueMergeAudit, "target"),
                },
            )
            if source.title_key != target.title_key:
                CatalogueAlias.objects.get_or_create(
                    item=target,
                    title_key=source.title_key,
                    language="",
                    defaults={"title": source.title},
                )
            CatalogueItem.objects.filter(pk=source.pk).update(merged_into=target)
            CatalogueMergeAudit.objects.create(
                source=source, target=target, operator=operator
            )
            target.refresh_from_db()
            if not apply:
                transaction.set_rollback(True)
            return target
    except IntegrityError as error:
        raise MergeConflict(
            "A unique reference would collide. The records remain separate."
        ) from error
