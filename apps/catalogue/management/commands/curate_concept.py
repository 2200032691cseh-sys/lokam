from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogue.curation import curate_cited_detail
from apps.catalogue.models import Concept, ItemKind, Predicate
from apps.catalogue.relationships import record_edge
from apps.catalogue.services import public_items
from apps.catalogue.subtypes import CATALOGUE_SUBTYPES

RESOURCE_KINDS = {
    ItemKind.BOOK,
    ItemKind.BOOK_EDITION,
    ItemKind.MOVIE,
    ItemKind.HISTORY,
    ItemKind.LEARNING,
}


class Command(BaseCommand):
    help = "Create a cited concept and stage reviewed reading, viewing or historical connections."

    def add_arguments(self, parser):
        parser.add_argument("public_id", type=UUID)
        parser.add_argument("subtype", choices=CATALOGUE_SUBTYPES["concept"])
        parser.add_argument("title")
        parser.add_argument("--scope-note", default="")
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
            .filter(kind__in=RESOURCE_KINDS, public_id__in=related_ids)
            .order_by("pk")
        )
        if len(targets) != len(related_ids):
            raise CommandError(
                "Each connection needs an eligible public catalogue record."
            )
        try:
            item, source = curate_cited_detail(
                public_id=options["public_id"],
                kind=ItemKind.CONCEPT,
                subtype=options["subtype"],
                title=options["title"],
                model=Concept,
                values={"scope_note": options["scope_note"]},
                source_url=options["source"],
                revision=options["revision"],
                rights=options["rights"],
                relationships=bool(targets),
            )
            for target in targets:
                edge = record_edge(
                    item,
                    Predicate.SUBJECT,
                    target,
                    source=source,
                    statement_id=f"concept-link:{target.public_id}",
                )
                self.stdout.write(
                    f"Concept link {edge.pk}. Review its evidence before publication."
                )
        except (ValidationError, ValueError) as error:
            raise CommandError("Supply a valid concept and citation.") from error
        self.stdout.write(f"Concept record {item.public_id}.")
