from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from apps.catalogue.merges import suggest_duplicates
from apps.catalogue.services import public_items


class Command(BaseCommand):
    help = "List potential catalogue duplicates for review by title, creator and year."

    def add_arguments(self, parser):
        parser.add_argument("item_id", type=UUID)

    def handle(self, *args, **options):
        item = public_items().filter(public_id=options["item_id"]).first()
        if item is None:
            raise CommandError("Choose a current public catalogue item.")
        matches = list(suggest_duplicates(item))
        for candidate in matches:
            self.stdout.write(
                f"{candidate.public_id}  {candidate.evidence_score}  {candidate.title}"
            )
        if not matches:
            self.stdout.write("No secondary matches found.")
