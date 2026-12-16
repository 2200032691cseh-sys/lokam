from unittest.mock import Mock

import pytest

from scripts.deployment import public_health


def test_lok_069_health_gate_checks_expected_routes_without_following_redirects(
    monkeypatch,
):
    with pytest.raises(ValueError, match="approved HTTPS origin"):
        public_health.origin_host("http://release.example.test")
    with pytest.raises(ValueError, match="without a path"):
        public_health.origin_host("https://release.example.test/unapproved")
    client = Mock()
    client.getresponse.side_effect = [
        Mock(status=200, getheader=Mock(return_value="text/html")),
        Mock(status=200, read=Mock(return_value=b"ok\n")),
        Mock(status=503, read=Mock(return_value=b"unavailable\n")),
    ]
    connect = Mock(return_value=client)
    monkeypatch.setattr(public_health, "HTTPSConnection", connect)
    assert public_health.run("https://release.example.test") == {
        "landing": True,
        "liveness": True,
        "readiness": False,
    }
    connect.assert_called_once_with("release.example.test", port=None, timeout=5)
    assert [call.args for call in client.request.call_args_list] == [
        ("GET", "/"),
        ("GET", "/health/live/"),
        ("GET", "/health/ready/"),
    ]
