from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogue.models import ItemKind, Predicate, SourceProvider
from apps.catalogue.relationships import WORK_KINDS, record_edge
from apps.catalogue.services import public_items, record_source

RELATED_PREDICATES = {
    ItemKind.CUISINE: Predicate.CUISINE,
    ItemKind.DISH: Predicate.SUBJECT,
    ItemKind.HISTORY: Predicate.SUBJECT,
    ItemKind.LANGUAGE: Predicate.LANGUAGE,
    ItemKind.MYTHOLOGY: Predicate.MYTHOLOGY,
    ItemKind.PLACE: Predicate.LOCATED_IN,
    **{
        kind: Predicate.SUBJECT
        for kind in WORK_KINDS | {ItemKind.MUSIC_ALBUM, ItemKind.MUSIC_RELEASE}
    },
}


class Command(BaseCommand):
    help = "Record an unreviewed source-backed link from a public cultural subject."

    def add_arguments(self, parser):
        parser.add_argument("culture_id", type=UUID)
        parser.add_argument("target_id", type=UUID)
        parser.add_argument("--source", required=True)
        parser.add_argument("--revision", required=True)
        parser.add_argument("--rights", required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        items = public_items().in_bulk(
            (options["culture_id"], options["target_id"]), field_name="public_id"
        )
        culture = items.get(options["culture_id"])
        target = items.get(options["target_id"])
        if (
            culture is None
            or culture.kind != ItemKind.CULTURE
            or target is None
            or target.kind not in RELATED_PREDICATES
        ):
            raise CommandError(
                "Supply a public cultural subject and an eligible public target."
            )
        reference = f"culture-link:{target.public_id}"
        try:
            source = record_source(
                culture,
                provider=SourceProvider.MANUAL,
                reference=reference,
                revision=options["revision"],
                url=options["source"],
                licence=options["rights"],
                fields={"relationship"},
                show_credit=True,
            )
            edge = record_edge(
                culture,
                RELATED_PREDICATES[target.kind],
                target,
                source=source,
                statement_id=reference,
            )
        except (ValidationError, ValueError) as error:
            raise CommandError("Supply valid relationship evidence.") from error
        self.stdout.write(
            f"Culture link {edge.pk}. Review its evidence before publication."
        )
