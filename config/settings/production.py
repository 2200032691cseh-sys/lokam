"""Fail closed when production configuration is incomplete."""

import os
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.core.validators import validate_email

from .base import *  # noqa: F403
from .base import DATABASES as BASE_DATABASES
from .base import MIDDLEWARE as BASE_MIDDLEWARE
from .base import STORAGES as BASE_STORAGES
from .base import required_setting

SECRET_KEY = required_setting("LOKAM_SECRET_KEY")
ALLOWED_HOSTS = [
    host.strip()
    for host in required_setting("LOKAM_ALLOWED_HOSTS").split(",")
    if host.strip()
]
if not ALLOWED_HOSTS or any(
    "*" in host or host.startswith(".") for host in ALLOWED_HOSTS
):
    raise ImproperlyConfigured("LOKAM_ALLOWED_HOSTS must contain explicit hostnames.")

try:
    db_connection_age = int(os.environ.get("LOKAM_DB_CONN_MAX_AGE", "0"))
except ValueError as error:
    raise ImproperlyConfigured("LOKAM_DB_CONN_MAX_AGE must be an integer.") from error
if not 0 <= db_connection_age <= 60:
    raise ImproperlyConfigured("LOKAM_DB_CONN_MAX_AGE must be between 0 and 60.")

DATABASES = {
    "default": {
        **BASE_DATABASES["default"],
        "HOST": required_setting("LOKAM_DB_HOST"),
        "NAME": required_setting("LOKAM_DB_NAME"),
        "USER": required_setting("LOKAM_DB_USER"),
        "PASSWORD": required_setting("LOKAM_DB_PASSWORD"),
        "CONN_MAX_AGE": db_connection_age,
        "CONN_HEALTH_CHECKS": db_connection_age > 0,
        "OPTIONS": {
            "connect_timeout": 5,
            "sslmode": "verify-full",
            "sslrootcert": os.environ.get("LOKAM_DB_SSLROOTCERT", "system"),
        },
    }
}

LOKAM_PUBLIC_ORIGIN = required_setting("LOKAM_PUBLIC_ORIGIN").rstrip("/")
origin = urlsplit(LOKAM_PUBLIC_ORIGIN)
if (
    origin.scheme != "https"
    or origin.hostname not in ALLOWED_HOSTS
    or origin.username
    or origin.path
    or origin.query
    or origin.fragment
):
    raise ImproperlyConfigured("LOKAM_PUBLIC_ORIGIN must be an allowed HTTPS origin.")

SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = os.environ.get("LOKAM_HSTS_INCLUDE_SUBDOMAINS") == "1"
SECURE_HSTS_PRELOAD = os.environ.get("LOKAM_HSTS_PRELOAD") == "1"
if SECURE_HSTS_PRELOAD and not SECURE_HSTS_INCLUDE_SUBDOMAINS:
    raise ImproperlyConfigured("HSTS preload requires HTTPS on all subdomains.")
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

if os.environ.get("LOKAM_TRUST_PROXY_TLS") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

private_root = Path(required_setting("LOKAM_PRIVATE_STORAGE_ROOT"))
journal_root = Path(required_setting("LOKAM_ERASURE_JOURNAL"))
if not all(root.is_absolute() for root in (private_root, journal_root)):
    raise ImproperlyConfigured("Storage and erasure journal roots must be absolute.")
if private_root.resolve().is_relative_to(
    journal_root.resolve()
) or journal_root.resolve().is_relative_to(private_root.resolve()):
    raise ImproperlyConfigured("Storage and erasure journal roots must be separate.")

STORAGES = {
    **BASE_STORAGES,
    "private": {
        **BASE_STORAGES["private"],
        "OPTIONS": {
            "location": private_root,
            "file_permissions_mode": 0o600,
            "directory_permissions_mode": 0o700,
        },
    },
    "erasure": {
        **BASE_STORAGES["erasure"],
        "OPTIONS": {**BASE_STORAGES["erasure"]["OPTIONS"], "location": journal_root},
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
MIDDLEWARE = [
    BASE_MIDDLEWARE[0],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "config.browser_security.content_security_policy",
    *BASE_MIDDLEWARE[1:],
]

email_transport = os.environ.get("LOKAM_EMAIL_TRANSPORT", "smtp")
if email_transport == "smtp":
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = required_setting("LOKAM_SMTP_HOST")
    EMAIL_HOST_USER = required_setting("LOKAM_SMTP_USER")
    EMAIL_HOST_PASSWORD = required_setting("LOKAM_SMTP_PASSWORD")
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True
elif email_transport == "mailersend":
    EMAIL_BACKEND = "apps.accounts.email_backend.MailerSendEmailBackend"
    LOKAM_MAILERSEND_API_TOKEN = required_setting("LOKAM_MAILERSEND_API_TOKEN")
else:
    raise ImproperlyConfigured("LOKAM_EMAIL_TRANSPORT must be smtp or mailersend.")
EMAIL_TIMEOUT = 5
DEFAULT_FROM_EMAIL = required_setting("LOKAM_DEFAULT_FROM_EMAIL")
validate_email(DEFAULT_FROM_EMAIL)
