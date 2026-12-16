from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.portability.models import ExportJob


class Command(BaseCommand):
    help = "Clear expired payloads from owner data exports."

    def handle(self, *args, **options):
        cleared = ExportJob.objects.filter(
            expires_at__lte=timezone.now(), payload__isnull=False
        ).update(payload=None)
        self.stdout.write(f"Cleared {cleared} expired export payloads.")
