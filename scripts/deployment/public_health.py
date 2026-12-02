"""Check a configured Lokam release origin over HTTPS without mutating it."""

import argparse
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlsplit


def origin_host(origin):
    parts = urlsplit(origin)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or parts.path not in {"", "/"}
        or parts.query
        or parts.fragment
    ):
        raise ValueError("Use the approved HTTPS origin without a path.")
    return parts.hostname, parts.port


def run(origin):
    host, port = origin_host(origin)
    client = HTTPSConnection(host, port=port, timeout=5)
    results = {}
    try:
        for label, route, expected in (
            ("landing", "/", None),
            ("liveness", "/health/live/", b"ok\n"),
            ("readiness", "/health/ready/", b"ok\n"),
        ):
            client.request("GET", route, headers={"Accept": "text/html, text/plain"})
            response = client.getresponse()
            if expected is None:
                results[label] = response.status == 200 and "text/html" in (
                    response.getheader("Content-Type") or ""
                )
            else:
                results[label] = (
                    response.status == 200 and response.read(16) == expected
                )
            response.close()
            client.close()
    finally:
        client.close()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="Approved Lokam HTTPS service origin")
    args = parser.parse_args()
    try:
        results = run(args.origin)
    except (ValueError, OSError, HTTPException):
        parser.exit(1, "HTTPS health check failed.\n")
    for label, passed in results.items():
        print(f"{label} {'PASS' if passed else 'FAIL'}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
