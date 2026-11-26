from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogue.models import CatalogueItem, Culture, ItemKind, SourceProvider
from apps.catalogue.services import record_source
from apps.catalogue.subtypes import CATALOGUE_SUBTYPES


class Command(BaseCommand):
    help = "Create a sourced public cultural subject after reviewing its metadata."

    def add_arguments(self, parser):
        parser.add_argument("public_id", type=UUID)
        parser.add_argument(
            "subtype",
            choices=CATALOGUE_SUBTYPES["culture"].keys() - {"personal-heritage"},
        )
        parser.add_argument("title")
        parser.add_argument("--local-name", default="")
        parser.add_argument("--source", required=True)
        parser.add_argument("--revision", required=True)
        parser.add_argument("--rights", required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        title = options["title"].strip()
        local_name = options["local_name"].strip()
        if not title or len(title) > 240 or len(local_name) > 240:
            raise CommandError(
                "Supply a title and optional local name of at most 240 characters."
            )
        try:
            item, created = CatalogueItem.objects.get_or_create(
                public_id=options["public_id"],
                defaults={
                    "kind": ItemKind.CULTURE,
                    "subtype": options["subtype"],
                    "title": title,
                    "is_public": True,
                },
            )
            if (
                item.owner_id is not None
                or not item.is_public
                or (item.kind, item.subtype, item.title)
                != (ItemKind.CULTURE, options["subtype"], title)
            ):
                raise CommandError("This ID belongs to a different catalogue record.")
            if created:
                Culture.objects.create(item=item, local_name=local_name)
            elif (
                getattr(item, "culture", None) is None
                or item.culture.local_name != local_name
            ):
                raise CommandError("This ID has different cultural metadata.")
            record_source(
                item,
                provider=SourceProvider.MANUAL,
                reference="culture-metadata",
                revision=options["revision"],
                url=options["source"],
                licence=options["rights"],
                fields={"title", "subtype", "local_name"}
                if local_name
                else {"title", "subtype"},
                show_credit=True,
            )
        except (ValidationError, ValueError) as error:
            raise CommandError(
                "Supply valid catalogue metadata and source evidence."
            ) from error
        self.stdout.write(f"Cultural subject {item.public_id}.")
