"""Restore into a new isolated PostgreSQL database and private media root."""

import argparse
import os
import re
import shutil
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from scripts.backup.bundle import read_archive, run


def apply_snapshot(
    encrypted,
    identity,
    target,
    media_root,
    journal,
    *,
    env,
    work_root,
    age="age",
    pg_restore="pg_restore",
    createdb="createdb",
):
    if not re.fullmatch(r"lokam_restore_[a-z0-9_]{1,48}", target):
        raise ValueError("Use a new lokam_restore_ database name.")
    if not journal.is_dir() or media_root.exists() or not work_root.is_dir():
        raise ValueError(
            "Provide the current journal, protected scratch, and a new media path."
        )
    if media_root.resolve().is_relative_to(journal.resolve()):
        raise ValueError("The restore media path cannot be inside the erasure journal.")
    started = monotonic()
    with tempfile.TemporaryDirectory(dir=work_root) as folder:
        scratch = Path(folder)
        archive = scratch / "snapshot.tar"
        run(
            [
                age,
                "--decrypt",
                "--identity",
                str(identity),
                "--output",
                str(archive),
                str(encrypted),
            ]
        )
        staged = scratch / "staged"
        staged.mkdir()
        manifest = read_archive(archive, staged)
        snapshot_time = datetime.fromisoformat(manifest["created_at"])
        if target == manifest["source"] or snapshot_time > datetime.now(UTC):
            raise ValueError("The snapshot metadata is incompatible with the restore.")
        run([createdb, "--maintenance-db=postgres", target], env=env)
        run(
            [
                pg_restore,
                "--exit-on-error",
                "--single-transaction",
                "--no-owner",
                "--no-acl",
                "--dbname",
                target,
                str(staged / "database.dump"),
            ],
            env=env,
        )
        (staged / "media").mkdir(exist_ok=True)
        shutil.copytree(staged / "media", media_root)
        django_env = {
            **env,
            "LOKAM_DB_NAME": target,
            "LOKAM_DB_HOST": env.get("PGHOST", "127.0.0.1"),
            "LOKAM_DB_PORT": env.get("PGPORT", "5432"),
            "LOKAM_DB_USER": env["PGUSER"],
            "LOKAM_DB_PASSWORD": env.get("PGPASSWORD", ""),
            "LOKAM_PRIVATE_STORAGE_ROOT": str(media_root.resolve()),
            "LOKAM_ERASURE_JOURNAL": str(journal.resolve()),
        }
        manage = Path(__file__).resolve().parents[2] / "manage.py"
        run(
            [sys.executable, str(manage), "replay_erasure_journal", "--apply"],
            env=django_env,
        )
    return (datetime.now(UTC) - snapshot_time).total_seconds(), monotonic() - started


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated", action="store_true", required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument("--journal", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    args = parser.parse_args()
    try:
        age_seconds, restore_seconds = apply_snapshot(
            args.snapshot,
            args.identity,
            args.target,
            args.media,
            args.journal,
            env=os.environ,
            work_root=args.scratch,
        )
    except (OSError, RuntimeError, ValueError, KeyError):
        parser.exit(
            1, "Restore is incomplete. Keep the recovery environment isolated.\n"
        )
    print(
        f"Snapshot age {age_seconds:.2f} s, restore and erasure replay {restore_seconds:.2f} s."
    )


if __name__ == "__main__":
    main()
