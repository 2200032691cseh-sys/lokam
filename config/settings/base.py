"""Shared environment-driven settings."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parents[2]


def required_setting(name):
    value = os.environ.get(name)
    if not value:
        raise ImproperlyConfigured(f"{name} must be set.")
    return value


SECRET_KEY = os.environ.get("LOKAM_SECRET_KEY", "")
ALLOWED_HOSTS = []
DEBUG = False
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

INSTALLED_APPS = [
    "django.contrib.postgres",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.accounts",
    "apps.jobs",
    "apps.profiles",
    "apps.catalogue",
    "apps.integrations",
    "apps.libraries",
    "apps.collections",
    "apps.memories",
    "apps.timeline",
    "apps.discovery",
    "apps.social",
    "apps.moderation",
    "apps.portability",
    "apps.operations",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "apps.media",
]
LOKAM_JOB_HANDLERS = {
    "ops-smoke": "apps.jobs.probes.staging_probe",
    "library-import": "apps.portability.imports.run_import",
    "library-export": "apps.portability.exports.run_export",
    "account-erasure": "apps.portability.erasure.run_erasure",
    "account-mail": "apps.accounts.services.send_account_mail",
    "process-media": "apps.media.services.process_media",
    "delete-media": "apps.media.services.delete_media",
    "enrich-book": "apps.integrations.book_editions.fetch_editions_job",
    "enrich-screen": "apps.integrations.screen_metadata.enrich_screen_job",
    "enrich-tv": "apps.integrations.tvmaze.enrich_show_job",
    "enrich-tv-season": "apps.integrations.tvmaze.enrich_season_job",
    "enrich-music": "apps.integrations.musicbrainz.enrich_music_job",
}
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.VerifiedEmailBackend"]
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
LOGIN_URL = "accounts:login"
LOKAM_PUBLIC_ORIGIN = os.environ.get(
    "LOKAM_PUBLIC_ORIGIN", "http://127.0.0.1:8000"
).rstrip("/")
SECURE_REFERRER_POLICY = "no-referrer"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"event": {"format": "%(message)s"}},
    "handlers": {
        "operational_events": {
            "class": "logging.StreamHandler",
            "formatter": "event",
        },
    },
    "loggers": {
        "lokam.operations": {
            "handlers": ["operational_events"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.operations.middleware.record_operational_response",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "apps.accounts.middleware.enforce_session_generation",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("LOKAM_DB_NAME", "lokam"),
        "USER": os.environ.get("LOKAM_DB_USER", "lokam"),
        "PASSWORD": os.environ.get("LOKAM_DB_PASSWORD", ""),
        "HOST": os.environ.get("LOKAM_DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("LOKAM_DB_PORT", "5432"),
        "OPTIONS": {"connect_timeout": 5},
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
LOKAM_PUBLIC_MAP_TILES = os.environ.get("LOKAM_PUBLIC_MAP_TILES", "0") == "1"
LOKAM_SEMANTIC_ENABLED = os.environ.get("LOKAM_SEMANTIC_ENABLED", "0") == "1"
LOKAM_TMDB_SUGGESTIONS_ENABLED = (
    os.environ.get("LOKAM_TMDB_SUGGESTIONS_ENABLED", "0") == "1"
)
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    "private": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {
            "location": os.environ.get("LOKAM_PRIVATE_STORAGE_ROOT", BASE_DIR / "media")
        },
    },
    "erasure": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {
            "location": os.environ.get(
                "LOKAM_ERASURE_JOURNAL", BASE_DIR / "backups" / "erasure"
            ),
            "file_permissions_mode": 0o600,
            "directory_permissions_mode": 0o700,
        },
    },
}
LOKAM_MEDIA_UPLOAD_BYTES = 8 * 1024 * 1024
LOKAM_MEDIA_USER_BYTES = 100 * 1024 * 1024
FILE_UPLOAD_HANDLERS = [
    "apps.media.uploads.LimitFileUploadHandler",
    "django.core.files.uploadhandler.MemoryFileUploadHandler",
    "django.core.files.uploadhandler.TemporaryFileUploadHandler",
]
DATA_UPLOAD_MAX_NUMBER_FILES = 8
