from base64 import b32decode
from binascii import Error
from getpass import getpass

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.moderation.workflow import REVIEW, TRIAGE, can


class Command(BaseCommand):
    help = "Enroll a staff authenticator from a separately generated Base32 secret."

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, **options):
        user = (
            get_user_model()
            .objects.filter(username=options["username"], email_verified=True)
            .first()
        )
        if user is None or not (can(user, REVIEW) or can(user, TRIAGE)):
            raise CommandError("This account is ineligible for staff verification.")
        try:
            secret = (
                getpass("Authenticator secret (Base32): ").strip().upper().rstrip("=")
            )
            key = b32decode(secret + "=" * (-len(secret) % 8))
        except (Error, EOFError) as exc:
            raise CommandError("Invalid authenticator secret.") from exc
        if not 20 <= len(key) <= 40:
            raise CommandError("Use a securely generated 20–40 byte secret.")
        TOTPDevice.objects.get_or_create(
            user=user,
            key=key.hex(),
            defaults={"name": "Staff authenticator", "confirmed": True},
        )
        self.stdout.write("Authenticator enrolled.")
