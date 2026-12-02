from django.conf import settings


def content_security_policy(get_response):
    images = [
        "'self'",
        "data:",
        "https://upload.wikimedia.org",
        "https://covers.openlibrary.org",
    ]
    if settings.LOKAM_PUBLIC_MAP_TILES:
        images.append("https://tile.openstreetmap.org")
    directives = (
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        f"img-src {' '.join(images)}",
        "object-src 'none'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
        "form-action 'self'",
    )
    policy = "; ".join(directives)

    def middleware(request):
        response = get_response(request)
        response.headers["Content-Security-Policy"] = policy
        return response

    return middleware
