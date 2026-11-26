from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.catalogue.merges import MergeConflict, merge_public_items


class Command(BaseCommand):
    help = "Dry-run or apply a reviewed merge between two public catalogue items."

    def add_arguments(self, parser):
        parser.add_argument("source_id", type=UUID)
        parser.add_argument("target_id", type=UUID)
        parser.add_argument("--operator", required=True, help="Active staff username.")
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--reviewed", action="store_true")

    def handle(self, *args, **options):
        if options["apply"] and not options["reviewed"]:
            raise CommandError(
                "Review the dry run before applying a merge with --reviewed."
            )
        operator = (
            get_user_model()
            .objects.filter(username=options["operator"], is_active=True, is_staff=True)
            .first()
        )
        if operator is None:
            raise CommandError("Choose an active staff operator.")
        try:
            target = merge_public_items(
                options["source_id"],
                options["target_id"],
                operator=operator,
                apply=options["apply"],
            )
        except MergeConflict as error:
            raise CommandError(error.messages[0]) from error
        verb = "Merged into" if options["apply"] else "Dry run passed for"
        self.stdout.write(f"{verb} {target.public_id}.")
