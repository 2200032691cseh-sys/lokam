from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogue.models import (
    CatalogueItem,
    Cuisine,
    Dish,
    ItemKind,
    Predicate,
    SourceProvider,
)
from apps.catalogue.relationships import record_edge
from apps.catalogue.services import public_items, record_source

FOOD_MODELS = {ItemKind.CUISINE: Cuisine, ItemKind.DISH: Dish}
LINKS = {
    "region": (ItemKind.PLACE, Predicate.LOCATED_IN),
    "culture": (ItemKind.CULTURE, Predicate.CULTURE),
    "cuisine": (ItemKind.CUISINE, Predicate.CUISINE),
}


class Command(BaseCommand):
    help = "Create a sourced dish or cuisine and optionally stage links for review."

    def add_arguments(self, parser):
        parser.add_argument("public_id", type=UUID)
        parser.add_argument("kind", choices=FOOD_MODELS)
        parser.add_argument("title")
        parser.add_argument("--source", required=True)
        parser.add_argument("--revision", required=True)
        parser.add_argument("--rights", required=True)
        parser.add_argument("--ingredients", default="")
        parser.add_argument("--flavours", default="")
        parser.add_argument("--textures", default="")
        parser.add_argument("--regional-tradition", default="")
        for option in LINKS:
            parser.add_argument(f"--{option}", type=UUID)

    @transaction.atomic
    def handle(self, *args, **options):
        kind = options["kind"]
        title = options["title"].strip()
        dish_fields = ("ingredients", "flavours", "textures")
        selected_fields = (
            dish_fields if kind == ItemKind.DISH else ("regional_tradition",)
        )
        rejected_fields = (
            ("regional_tradition",) if kind == ItemKind.DISH else dish_fields
        )
        if (
            any(options[field] for field in rejected_fields)
            or not title
            or len(title) > 240
        ):
            raise CommandError(
                "Supply a valid title and fields for the selected food type."
            )
        fields = {name: options[name].strip() for name in selected_fields}
        try:
            item, _ = CatalogueItem.objects.get_or_create(
                public_id=options["public_id"],
                defaults={"kind": kind, "title": title, "is_public": True},
            )
            if (
                item.owner_id is not None
                or not item.is_public
                or (item.kind, item.title) != (kind, title)
            ):
                raise CommandError("This ID belongs to a different catalogue record.")
            model = FOOD_MODELS[kind]
            model(**fields).clean_fields(exclude=["item"])
            detail, _ = model.objects.get_or_create(item=item, defaults=fields)
            if any(getattr(detail, name) != value for name, value in fields.items()):
                raise CommandError("This ID has different food metadata.")
            permitted = {"title", *(name for name, value in fields.items() if value)}
            if any(options[key] for key in LINKS):
                permitted.add("relationship")
            source = record_source(
                item,
                provider=SourceProvider.MANUAL,
                reference="food-metadata",
                revision=options["revision"],
                url=options["source"],
                licence=options["rights"],
                fields=permitted,
                show_credit=True,
            )
            for key, (target_kind, predicate) in LINKS.items():
                if identifier := options[key]:
                    target = (
                        public_items()
                        .filter(public_id=identifier, kind=target_kind)
                        .first()
                    )
                    if target is None:
                        raise CommandError(
                            f"The {key} must refer to an eligible public item."
                        )
                    edge = record_edge(
                        item,
                        predicate,
                        target,
                        source=source,
                        statement_id=f"food-link:{identifier}",
                    )
                    self.stdout.write(
                        f"Food link {edge.pk}. Review its evidence before publication."
                    )
        except (ValidationError, ValueError) as error:
            raise CommandError(
                "Supply valid food metadata and source evidence."
            ) from error
        self.stdout.write(f"Food record {item.public_id}.")
