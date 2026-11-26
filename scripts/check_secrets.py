"""Fail on flagged secrets in repository files without printing values."""

import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    indexed = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
    )
    paths = [
        name
        for name in sorted(set(indexed.decode().split("\0")))
        if name and (root / name).is_file()
    ]
    findings = {}
    for start in range(0, len(paths), 100):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "detect_secrets",
                "scan",
                "--",
                *paths[start : start + 100],
            ],
            cwd=root,
            capture_output=True,
            check=True,
        )
        findings.update(json.loads(result.stdout)["results"])
    for path, matches in sorted(findings.items()):
        for match in matches:
            print(f"{path}:{match['line_number']}: {match['type']}")
    if not findings:
        print("No potential secrets flagged in repository paths.")
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
