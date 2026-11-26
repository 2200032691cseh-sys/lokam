from datetime import timedelta
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.catalogue.models import SourceProvider
from apps.catalogue.services import public_items, record_source
from apps.discovery.providers import record_provider_suggestion


class Command(BaseCommand):
    help = "Record a permitted external recommendation between known public records."

    def add_arguments(self, parser):
        parser.add_argument("seed_id", type=UUID)
        parser.add_argument("target_id", type=UUID)
        parser.add_argument(
            "--provider",
            choices=[SourceProvider.TMDB],
            required=True,
        )
        parser.add_argument("--url", required=True)
        parser.add_argument("--reference", required=True)
        parser.add_argument("--revision", required=True)
        parser.add_argument("--rights", required=True)
        parser.add_argument("--days", type=int, default=7)
        parser.add_argument("--rights-reviewed", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        if not options["rights_reviewed"] or not 1 <= options["days"] <= 30:
            raise CommandError(
                "Review reuse rights and choose an expiry between 1 and 30 days."
            )
        records = {
            item.public_id: item
            for item in public_items()
            .select_for_update()
            .filter(public_id__in=(options["seed_id"], options["target_id"]))
            .order_by("pk")
        }
        if len(records) != 2:
            raise CommandError("Choose two different public catalogue records.")
        seed, target = records[options["seed_id"]], records[options["target_id"]]
        try:
            source = record_source(
                seed,
                provider=options["provider"],
                reference=options["reference"],
                revision=options["revision"],
                url=options["url"],
                fields={"suggestion"},
                licence=options["rights"],
                show_credit=True,
            )
            suggestion = record_provider_suggestion(
                seed,
                target,
                source=source,
                expires_at=timezone.now() + timedelta(days=options["days"]),
            )
        except (ValidationError, ValueError) as error:
            raise CommandError("The provider evidence or dates are invalid.") from error
        self.stdout.write(f"Recorded source-backed suggestion {suggestion.pk}.")
