from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogue.curation import curate_cited_detail
from apps.catalogue.models import ItemKind, LearningResource, Predicate
from apps.catalogue.relationships import record_edge
from apps.catalogue.services import public_items
from apps.catalogue.subtypes import CATALOGUE_SUBTYPES


class Command(BaseCommand):
    help = "Create cited learning material and stage links to related public interests."

    def add_arguments(self, parser):
        parser.add_argument("public_id", type=UUID)
        parser.add_argument("subtype", choices=CATALOGUE_SUBTYPES["learning"])
        parser.add_argument("title")
        parser.add_argument("--summary", default="")
        parser.add_argument("--resource-url", default="")
        parser.add_argument("--feed-url", default="")
        parser.add_argument("--source", required=True)
        parser.add_argument("--revision", required=True)
        parser.add_argument("--rights", required=True)
        parser.add_argument("--related", action="append", type=UUID, default=[])

    @transaction.atomic
    def handle(self, *args, **options):
        related_ids = set(options["related"])
        if len(related_ids) > 12:
            raise CommandError("Supply at most twelve related items per citation.")
        targets = list(public_items().filter(public_id__in=related_ids).order_by("pk"))
        if len(targets) != len(related_ids):
            raise CommandError("Each link needs a public catalogue record.")
        try:
            item, source = curate_cited_detail(
                public_id=options["public_id"],
                kind=ItemKind.LEARNING,
                subtype=options["subtype"],
                title=options["title"],
                model=LearningResource,
                values={
                    key: options[key] for key in ("summary", "resource_url", "feed_url")
                },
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
                    statement_id=f"learning-link:{target.public_id}",
                )
                self.stdout.write(
                    f"Learning link {edge.pk}. Review its evidence before publication."
                )
        except (ValidationError, ValueError) as error:
            raise CommandError("Supply valid links, metadata and citation.") from error
        self.stdout.write(f"Learning record {item.public_id}.")
