from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogue.models import (
    CatalogueItem,
    ItemKind,
    MythologicalEntity,
    Predicate,
    SourceProvider,
)
from apps.catalogue.relationships import record_edge
from apps.catalogue.services import public_items, record_source
from apps.catalogue.subtypes import CATALOGUE_SUBTYPES

LINKS = {
    "place": ({ItemKind.PLACE}, Predicate.TRADITION_PLACE),
    "history": ({ItemKind.HISTORY}, Predicate.TRADITION_CONTEXT),
    "culture": ({ItemKind.CULTURE}, Predicate.CULTURE),
    "work": (
        {ItemKind.BOOK, ItemKind.BOOK_EDITION, ItemKind.MOVIE, ItemKind.SHOW},
        Predicate.MYTHOLOGY,
    ),
}


class Command(BaseCommand):
    help = "Record a cited myth, folktale or tradition with optional reviewable links."

    def add_arguments(self, parser):
        parser.add_argument("public_id", type=UUID)
        parser.add_argument("subtype", choices=CATALOGUE_SUBTYPES["mythology"])
        parser.add_argument("title")
        parser.add_argument("--tradition-name", default="")
        parser.add_argument("--source", required=True)
        parser.add_argument("--revision", required=True)
        parser.add_argument("--rights", required=True)
        for name in LINKS:
            parser.add_argument(f"--{name}", type=UUID)

    @transaction.atomic
    def handle(self, *args, **options):
        title = options["title"].strip()
        tradition = options["tradition_name"].strip()
        if not title or len(title) > 240 or len(tradition) > 240:
            raise CommandError(
                "Use a title and optional tradition name of at most 240 characters."
            )
        try:
            item, _ = CatalogueItem.objects.get_or_create(
                public_id=options["public_id"],
                defaults={
                    "kind": ItemKind.MYTHOLOGY,
                    "subtype": options["subtype"],
                    "title": title,
                    "is_public": True,
                },
            )
            if (
                item.owner_id is not None
                or not item.is_public
                or (item.kind, item.title, item.subtype)
                != (ItemKind.MYTHOLOGY, title, options["subtype"])
            ):
                raise CommandError("This ID belongs to a different catalogue record.")
            detail, _ = MythologicalEntity.objects.get_or_create(
                item=item, defaults={"tradition_name": tradition}
            )
            if detail.tradition_name != tradition:
                raise CommandError("This ID has a different recorded tradition.")
            fields = {"title", "subtype"}
            if tradition:
                fields.add("tradition_name")
            if any(options[name] for name in LINKS):
                fields.add("relationship")
            source = record_source(
                item,
                provider=SourceProvider.MANUAL,
                reference="tradition-metadata",
                revision=options["revision"],
                url=options["source"],
                licence=options["rights"],
                fields=fields,
                show_credit=True,
            )
            for name, (kinds, predicate) in LINKS.items():
                if identifier := options[name]:
                    target = (
                        public_items()
                        .filter(public_id=identifier, kind__in=kinds)
                        .first()
                    )
                    if target is None:
                        raise CommandError(
                            f"The {name} must refer to an eligible public item."
                        )
                    subject, related = (
                        (target, item) if name == "work" else (item, target)
                    )
                    edge = record_edge(
                        subject,
                        predicate,
                        related,
                        source=source,
                        statement_id=f"tradition-link:{identifier}",
                    )
                    self.stdout.write(
                        f"Tradition link {edge.pk}. Review its evidence before publication."
                    )
        except (ValidationError, ValueError) as error:
            raise CommandError("Supply a valid tradition and citation.") from error
        self.stdout.write(f"Tradition record {item.public_id}.")
