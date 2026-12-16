from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogue.identifiers import Namespace
from apps.catalogue.models import CatalogueItem, ItemKind, Language, SourceProvider
from apps.catalogue.services import bind_identifier, record_source
from apps.catalogue.subtypes import CATALOGUE_SUBTYPES


class Command(BaseCommand):
    help = "Create a public linguistic subject from reviewed source metadata."

    def add_arguments(self, parser):
        parser.add_argument("public_id", type=UUID)
        parser.add_argument("subtype", choices=CATALOGUE_SUBTYPES["language"])
        parser.add_argument("title")
        parser.add_argument("--writing-system", default="")
        parser.add_argument("--script-sample", default="")
        parser.add_argument("--source", required=True)
        parser.add_argument("--revision", required=True)
        parser.add_argument("--rights", required=True)
        parser.add_argument("--wikidata-id")

    @transaction.atomic
    def handle(self, *args, **options):
        title = options["title"].strip()
        values = {
            "writing_system": options["writing_system"].strip(),
            "script_sample": options["script_sample"].strip(),
        }
        if not title or len(title) > 240:
            raise CommandError("Supply a title of at most 240 characters.")
        try:
            Language(**values).clean_fields(exclude=["item"])
            item, _ = CatalogueItem.objects.get_or_create(
                public_id=options["public_id"],
                defaults={
                    "kind": ItemKind.LANGUAGE,
                    "title": title,
                    "subtype": options["subtype"],
                    "is_public": True,
                },
            )
            if (
                item.owner_id is not None
                or not item.is_public
                or (item.kind, item.title, item.subtype)
                != (ItemKind.LANGUAGE, title, options["subtype"])
            ):
                raise CommandError("This ID belongs to a different catalogue record.")
            detail, _ = Language.objects.get_or_create(item=item, defaults=values)
            if any(getattr(detail, name) != value for name, value in values.items()):
                raise CommandError("This ID has different language metadata.")
            fields = {
                "title",
                "subtype",
                *(name for name, value in values.items() if value),
            }
            if options["wikidata_id"]:
                bind_identifier(item, Namespace.WIKIDATA, options["wikidata_id"])
                fields.add("identifiers")
            record_source(
                item,
                provider=SourceProvider.MANUAL,
                reference="language-metadata",
                revision=options["revision"],
                url=options["source"],
                licence=options["rights"],
                fields=fields,
                show_credit=True,
            )
        except (ValidationError, ValueError) as error:
            raise CommandError(
                "Supply valid language metadata and source evidence."
            ) from error
        self.stdout.write(f"Language record {item.public_id}.")
