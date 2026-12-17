"""Send plain account mail through the MailerSend HTTPS API."""

import httpx
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class MailerSendEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        sent = 0
        with httpx.Client(
            timeout=settings.EMAIL_TIMEOUT,
            follow_redirects=False,
            trust_env=False,
            headers={"Authorization": f"Bearer {settings.LOKAM_MAILERSEND_API_TOKEN}"},
        ) as client:
            for message in email_messages:
                if not message.recipients():
                    continue
                try:
                    self._send(client, message)
                except (ValueError, OSError):
                    if not self.fail_silently:
                        raise
                else:
                    sent += 1
        return sent

    @staticmethod
    def _send(client, message):
        if (
            len(message.to) != 1
            or message.cc
            or message.bcc
            or message.attachments
            or message.reply_to
            or message.extra_headers
            or getattr(message, "alternatives", ())
            or message.content_subtype != "plain"
        ):
            raise ValueError(
                "MailerSend account mail requires one plain-text recipient."
            )

        try:
            response = client.post(
                "https://api.mailersend.com/v1/email",
                json={
                    "from": {"email": message.from_email},
                    "to": [{"email": message.to[0]}],
                    "subject": message.subject,
                    "text": message.body,
                },
            )
        except httpx.HTTPError:
            raise OSError("Could not reach the email provider.") from None

        if (
            response.status_code != 202
            or not response.headers.get("x-message-id")
            or response.headers.get("x-send-paused", "").lower() == "true"
            or response.content.strip()
        ):
            raise OSError("The email provider did not confirm queuing the message.")
