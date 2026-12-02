from base64 import b64encode
from secrets import token_urlsafe
from unittest.mock import Mock

import pytest

from config.staging_access import protect_staging


def test_staging_gate_allows_only_liveness_and_authenticated_requests():
    app = Mock(return_value=[b"application"])
    password = token_urlsafe(24)
    gate = protect_staging(app, password)
    response = Mock()

    for path in ("/", "/health/ready/", "/static/site.css"):
        gate({"REQUEST_METHOD": "GET", "PATH_INFO": path}, response)
        assert response.call_args.args[0] == "401 Unauthorized"
    gate({"REQUEST_METHOD": "HEAD", "PATH_INFO": "/health/live/"}, response)
    assert response.call_args.args[0] == "200 OK"
    app.assert_not_called()

    credentials = b64encode(f"lokam:{password}".encode()).decode()
    gate(
        {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/",
            "HTTP_AUTHORIZATION": f"Basic {credentials}",
        },
        response,
    )
    assert "HTTP_AUTHORIZATION" not in app.call_args.args[0]


def test_staging_gate_rejects_empty_configuration():
    with pytest.raises(ValueError):
        protect_staging(Mock(), "")
