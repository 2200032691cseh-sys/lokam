import os
import subprocess
from io import BytesIO
from tarfile import TarInfo
from tarfile import open as tar_open
from uuid import uuid4

import psycopg
import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from psycopg import sql

from apps.media.models import MediaAsset
from scripts.backup.bundle import digest, read_archive
from scripts.backup.create import create_snapshot
from scripts.restore.apply import apply_snapshot


def test_lok_061_snapshot_rejects_members_outside_manifest(tmp_path):
    archive = tmp_path / "unexpected.tar"
    with tar_open(archive, "w") as bundle:
        entry = TarInfo("unexpected-file")
        entry.size = 4
        bundle.addfile(entry, BytesIO(b"test"))
    stage = tmp_path / "stage"
    stage.mkdir()
    with pytest.raises(ValueError, match="Unexpected member"):
        read_archive(archive, stage)
    assert not list(stage.iterdir())


@pytest.mark.skipif(
    not os.environ.get("LOKAM_TEST_BACKUP_TOOLS"),
    reason="Requires age, age-keygen and PostgreSQL client binaries",
)
@pytest.mark.django_db(transaction=True)
def test_lok_061_encrypted_database_and_media_restore_with_erasure(tmp_path):
    from pathlib import Path

    root = Path(os.environ["LOKAM_TEST_BACKUP_TOOLS"])
    pg = Path(os.environ["LOKAM_TEST_PG_BIN"])
    suffix = ".exe" if os.name == "nt" else ""
    age = str(root / f"age{suffix}")
    pg_dump = str(pg / f"pg_dump{suffix}")
    pg_restore = str(pg / f"pg_restore{suffix}")
    createdb = str(pg / f"createdb{suffix}")
    config = connection.settings_dict
    env = {
        **os.environ,
        "PGDATABASE": config["NAME"],
        "PGUSER": config["USER"],
        "PGPASSWORD": config["PASSWORD"],
        "PGHOST": config["HOST"],
        "PGPORT": str(config["PORT"]),
        "DJANGO_SETTINGS_MODULE": "config.settings.test",
    }
    users = get_user_model()
    owner, removed = [
        users.objects.create_user(username=name, email=f"{name}@example.test")
        for name in ("retained", "removed")
    ]
    media, journal = tmp_path / "original-media", tmp_path / "journal"
    media.mkdir()
    journal.mkdir()
    for member in (owner, removed):
        key = f"{member.username}.bin"
        (media / key).write_bytes(member.username.encode("ascii"))
        MediaAsset.objects.create(
            owner=member,
            description="Fixture",
            input_key=key,
            reserved_bytes=20,
            input_bytes=20,
        )
    private_key = tmp_path / "fixture-identity"
    keygen = str(root / f"age-keygen{suffix}")
    subprocess.run([keygen, "-o", str(private_key)], check=True, capture_output=True)
    recipient = subprocess.check_output(
        [keygen, "-y", str(private_key)], text=True
    ).strip()
    encrypted = tmp_path / "snapshot.age"
    create_snapshot(
        encrypted,
        media,
        recipient,
        env=env,
        work_root=tmp_path,
        pg_dump=pg_dump,
        age=age,
    )
    assert encrypted.read_bytes().startswith(b"age-encryption.org/v1")

    (journal / f"{removed.erasure_id.hex}.erasure").write_text(
        removed.erasure_id.hex, encoding="ascii"
    )
    destination = tmp_path / "restored-media"
    target = f"lokam_restore_{uuid4().hex}"
    options = {
        "user": env["PGUSER"],
        "password": env["PGPASSWORD"],
        "host": env["PGHOST"],
        "port": env["PGPORT"],
    }
    try:
        age_seconds, restore_seconds = apply_snapshot(
            encrypted,
            private_key,
            target,
            destination,
            journal,
            env=env,
            work_root=tmp_path,
            age=age,
            pg_restore=pg_restore,
            createdb=createdb,
        )
        with psycopg.connect(dbname=target, **options) as restored:
            assert restored.execute(
                "SELECT username FROM accounts_user ORDER BY username"
            ).fetchall() == [("retained",)]
            assert restored.execute(
                "SELECT input_key FROM media_mediaasset"
            ).fetchall() == [("retained.bin",)]
        assert digest(media / "retained.bin") == digest(destination / "retained.bin")
        assert not (destination / "removed.bin").exists()
        assert age_seconds <= 86400 and restore_seconds <= 14400
        print(
            f"Local fixture snapshot age {age_seconds:.2f} s, restore and erasure replay {restore_seconds:.2f} s."
        )
    finally:
        with psycopg.connect(
            dbname="postgres", autocommit=True, **options
        ) as maintenance:
            maintenance.execute(
                sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(target))
            )
