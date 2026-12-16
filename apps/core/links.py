from urllib.parse import urlsplit

from django.core.exceptions import ValidationError


def web_link(value):
    try:
        parts = urlsplit(value)
        if (
            parts.scheme in {"http", "https"}
            and parts.hostname
            and parts.username is None
        ):
            return value
    except ValueError:
        pass
    return ""


def validate_web_link(value):
    if not web_link(value):
        raise ValidationError("Enter an HTTP or HTTPS URL without credentials.")
