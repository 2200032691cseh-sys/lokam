"""Access gate for a staging WSGI service behind an HTTPS proxy."""

from base64 import b64encode
from hmac import compare_digest


def protect_staging(application, password):
    if len(password) < 24 or not password.isascii():
        raise ValueError(
            "Configure a random ASCII staging password of at least 24 characters."
        )

    expected = b"Basic " + b64encode(f"lokam:{password}".encode("ascii"))

    def protected(environ, start_response):
        if environ.get("PATH_INFO") == "/health/live/" and environ.get(
            "REQUEST_METHOD"
        ) in {"GET", "HEAD"}:
            start_response(
                "200 OK",
                [("Content-Type", "text/plain"), ("Cache-Control", "no-store")],
            )
            return [b"ok\n"]

        authorization = environ.get("HTTP_AUTHORIZATION", "").encode("latin-1")
        if not compare_digest(authorization, expected):
            start_response(
                "401 Unauthorized",
                [
                    ("WWW-Authenticate", 'Basic realm="Lokam staging"'),
                    ("Cache-Control", "no-store"),
                    ("Content-Type", "text/plain"),
                ],
            )
            return [b"Staging sign-in required.\n"]

        forwarded = {
            key: value for key, value in environ.items() if key != "HTTP_AUTHORIZATION"
        }

        def private_response(status, headers, exc_info=None):
            headers = [
                (name, value)
                for name, value in headers
                if name.lower() != "cache-control"
            ]
            return start_response(
                status, [*headers, ("Cache-Control", "private, no-store")], exc_info
            )

        return application(forwarded, private_response)

    return protected
