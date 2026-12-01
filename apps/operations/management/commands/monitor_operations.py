import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.operations.monitor import sample


class Command(BaseCommand):
    help = "Report aggregate operational signals and optionally write a local responder alert."

    def add_arguments(self, parser):
        parser.add_argument("--backup", required=True, type=Path)
        parser.add_argument("--responder")
        parser.add_argument("--alert-file", type=Path)

    def handle(self, *args, **options):
        responder, destination = options["responder"], options["alert_file"]
        if (
            bool(responder) != bool(destination)
            or responder
            and (len(responder) > 100 or not responder.isprintable())
        ):
            raise CommandError("Use a short responder label with a new alert file.")
        try:
            result = sample(options["backup"])
            if result["alerts"] and destination:
                with destination.open("x", encoding="utf-8") as file:
                    json.dump({"responder": responder, **result}, file)
        except Exception:
            raise CommandError("Could not complete the operational sample.") from None
        self.stdout.write(json.dumps(result, sort_keys=True))
        if result["alerts"]:
            raise CommandError("Operational alerts are open.")
