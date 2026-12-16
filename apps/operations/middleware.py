import json
import logging
from time import monotonic

logger = logging.getLogger("lokam.operations")


def record_operational_response(get_response):
    def middleware(request):
        started = monotonic()
        response = get_response(request)
        duration_ms = round((monotonic() - started) * 1000)
        if response.status_code >= 500 or duration_ms >= 750:
            logger.warning(
                json.dumps(
                    {
                        "event": "http_server_error"
                        if response.status_code >= 500
                        else "http_slow",
                        "status": response.status_code,
                        "duration_ms": duration_ms,
                    }
                )
            )
        return response

    return middleware
