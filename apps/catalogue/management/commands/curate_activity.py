from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogue.curation import curate_cited_detail
from apps.catalogue.models import Activity, ItemKind, Predicate
from apps.catalogue.relationships import record_edge
from apps.catalogue.services import public_items
from apps.catalogue.subtypes import CATALOGUE_SUBTYPES

RELATED = {ItemKind.PLACE: Predicate.LOCATED_IN, ItemKind.LEARNING: Predicate.SUBJECT}


class Command(BaseCommand):
    help = "Create a cited activity and stage links to places and learning resources."

    def add_arguments(self, parser):
        parser.add_argument("public_id", type=UUID)
        parser.add_argument("subtype", choices=CATALOGUE_SUBTYPES["activity"])
        parser.add_argument("title")
        parser.add_argument("--overview", default="")
        parser.add_argument("--source", required=True)
        parser.add_argument("--revision", required=True)
        parser.add_argument("--rights", required=True)
        parser.add_argument("--related", action="append", type=UUID, default=[])

    @transaction.atomic
    def handle(self, *args, **options):
        related_ids = set(options["related"])
        if len(related_ids) > 12:
            raise CommandError("Supply at most twelve related items per citation.")
        targets = list(
            public_items()
            .filter(kind__in=RELATED, public_id__in=related_ids)
            .order_by("pk")
        )
        if len(targets) != len(related_ids):
            raise CommandError(
                "Each link needs a public destination or learning resource."
            )
        try:
            item, source = curate_cited_detail(
                public_id=options["public_id"],
                kind=ItemKind.ACTIVITY,
                subtype=options["subtype"],
                title=options["title"],
                model=Activity,
                values={"overview": options["overview"]},
                source_url=options["source"],
                revision=options["revision"],
                rights=options["rights"],
                relationships=bool(targets),
            )
            for target in targets:
                edge = record_edge(
                    item,
                    RELATED[target.kind],
                    target,
                    source=source,
                    statement_id=f"activity-link:{target.public_id}",
                )
                self.stdout.write(
                    f"Activity link {edge.pk}. Review its evidence before publication."
                )
        except (ValidationError, ValueError) as error:
            raise CommandError("Supply a valid activity and citation.") from error
        self.stdout.write(f"Activity record {item.public_id}.")
