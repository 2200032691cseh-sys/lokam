from django.core.management.base import BaseCommand, CommandError

from apps.portability.erasure import replay_erasure_journal


class Command(BaseCommand):
    help = "Apply erasure markers to an isolated recovery database before reopening it."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        if not options["apply"]:
            raise CommandError("Use --apply only in the isolated recovery environment.")
        try:
            count = replay_erasure_journal()
        except (OSError, ValueError) as exc:
            raise CommandError("The erasure journal could not be applied.") from exc
        self.stdout.write(f"Applied {count} erasure markers.")
