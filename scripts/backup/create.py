"""Make an age-encrypted archive of a quiesced PostgreSQL database and media."""

import argparse
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from .bundle import make_archive, read_archive, run


def create_snapshot(
    output, media_root, recipient, *, env, work_root, pg_dump="pg_dump", age="age"
):
    if not media_root.is_dir() or not work_root.is_dir() or output.exists():
        raise ValueError(
            "Provide existing input and scratch roots and a new output file."
        )
    if output.resolve().is_relative_to(
        media_root.resolve()
    ) or work_root.resolve().is_relative_to(media_root.resolve()):
        raise ValueError(
            "Keep the backup output and scratch space outside private media."
        )
    with tempfile.TemporaryDirectory(dir=work_root) as folder:
        scratch = Path(folder)
        archive = scratch / "snapshot.tar"
        created = datetime.now(UTC)
        run(
            [
                pg_dump,
                "--format=custom",
                "--no-owner",
                "--no-acl",
                "--file",
                str(scratch / "database.dump"),
            ],
            env=env,
        )
        make_archive(
            scratch,
            media_root,
            archive,
            {"created_at": created.isoformat(), "source": env["PGDATABASE"]},
        )
        checked = scratch / "checked"
        checked.mkdir()
        read_archive(archive, checked)
        with tempfile.TemporaryDirectory(dir=output.parent) as encrypted_folder:
            encrypted = Path(encrypted_folder) / "snapshot.age"
            run(
                [
                    age,
                    "--encrypt",
                    "--recipient",
                    recipient,
                    "--output",
                    str(encrypted),
                    str(archive),
                ]
            )
            os.link(encrypted, output)
    return created


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--writes-stopped", action="store_true", required=True)
    parser.add_argument("--media", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--recipient", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        created = create_snapshot(
            args.output,
            args.media,
            args.recipient,
            env=os.environ,
            work_root=args.scratch,
        )
    except (OSError, RuntimeError, ValueError, KeyError):
        parser.exit(
            1,
            "Backup did not complete. Check configuration and protected scratch storage.\n",
        )
    print(f"Encrypted snapshot created at {created.isoformat()}.")


if __name__ == "__main__":
    main()
