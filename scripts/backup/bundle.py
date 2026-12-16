"""Shared manifest handling for private backup and isolated restore."""

import json
import re
import subprocess
import tarfile
from hashlib import file_digest
from pathlib import Path, PurePosixPath


def run(arguments, *, env=None):
    process = subprocess.run(arguments, env=env, capture_output=True, check=False)
    if process.returncode:
        raise RuntimeError(f"{Path(arguments[0]).name} failed.")


def digest(path):
    with path.open("rb") as item:
        return file_digest(item, "sha256").hexdigest()


def archive_files(path):
    result = []
    for candidate in sorted(path.rglob("*")):
        if candidate.is_symlink():
            raise ValueError("Snapshot storage cannot contain symbolic links.")
        if candidate.is_file():
            result.append(candidate)
    return result


def make_archive(root, media_root, archive, snapshot):
    files = {"database.dump": root / "database.dump"}
    for path in archive_files(media_root):
        files["media/" + path.relative_to(media_root).as_posix()] = path
    manifest = {
        "version": 1,
        **snapshot,
        "sha256": {name: digest(path) for name, path in files.items()},
    }
    metadata = root / "manifest.json"
    metadata.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
    with tarfile.open(archive, "w") as bundle:
        bundle.add(metadata, arcname="manifest.json", recursive=False)
        for name, path in files.items():
            bundle.add(path, arcname=name, recursive=False)


def read_archive(archive, destination):
    with tarfile.open(archive, "r") as bundle:
        seen = set()
        for member in bundle.getmembers():
            path = PurePosixPath(member.name)
            if (
                not member.isfile()
                or member.name in seen
                or "\\" in member.name
                or path.is_absolute()
                or ".." in path.parts
                or str(path) != member.name
                or (
                    member.name not in {"database.dump", "manifest.json"}
                    and (
                        not path.parts
                        or path.parts[0] != "media"
                        or len(path.parts) < 2
                    )
                )
            ):
                raise ValueError("Unexpected member in the snapshot.")
            seen.add(member.name)
        bundle.extractall(destination, filter="data")
    metadata = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    hashes = metadata["sha256"]
    if (
        metadata["version"] != 1
        or "database.dump" not in hashes
        or seen != {"manifest.json", *hashes}
        or any(
            not re.fullmatch("[a-f0-9]{64}", expected)
            or digest(destination / name) != expected
            for name, expected in hashes.items()
        )
    ):
        raise ValueError("Snapshot manifest verification failed.")
    return metadata
