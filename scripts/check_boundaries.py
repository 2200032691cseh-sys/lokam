"""Check static import rules shared by all application modules."""

import ast
from pathlib import Path


def violations(path: Path, root: Path) -> list[str]:
    location = path.relative_to(root)
    app = location.parts[1]
    errors = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            modules = [node.module or ""]
            if node.module == "apps":
                modules = [f"apps.{alias.name}" for alias in node.names]
        else:
            continue
        for module in modules:
            parts = module.split(".")
            if app == "core" and parts[0] == "apps" and parts[1:2] != ["core"]:
                errors.append(f"{location}:{node.lineno}: core cannot import {module}")
            if location.parts[1:3] != ("integrations", "http.py") and (
                parts[0] in {"httpx", "requests"} or module == "urllib.request"
            ):
                errors.append(
                    f"{location}:{node.lineno}: use the provider HTTP gateway"
                )
    return errors


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    errors = [
        error
        for path in sorted((root / "apps").rglob("*.py"))
        for error in violations(path, root)
    ]
    for error in errors:
        print(error)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
