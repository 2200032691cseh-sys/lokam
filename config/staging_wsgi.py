"""Fail-closed WSGI entry point for the hosted staging copy."""

import os

from .staging_access import protect_staging

password = os.environ["LOKAM_STAGING_PASSWORD"]

from .wsgi import application as lokam_application  # noqa: E402

application = protect_staging(lokam_application, password)
