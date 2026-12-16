from datetime import timedelta
from secrets import token_urlsafe

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import ItemKind
from apps.jobs.services import claim, finish
from apps.libraries.services import save_manual_item
from apps.media.models import AssetState, MediaAsset
from apps.portability.models import ExportJob


@pytest.mark.django_db
def test_lok_056_reauthentication_rights_expiry_and_library_roundtrip(client):
    password = token_urlsafe(20)
    users = get_user_model()
    owner = users.objects.create_user(
        username="owner",
        email="owner@example.test",
        email_verified=True,
        password=password,
    )
    outsider = users.objects.create_user(
        username="outsider",
        email="outside@example.test",
        email_verified=True,
        password=password,
    )
    saved = save_manual_item(
        owner, kind=ItemKind.BOOK, title="=Personal archive", year=1998
    )
    saved.note = "Private note"
    saved.favourite = True
    saved.save(update_fields=["note", "favourite"])
    MediaAsset.objects.create(
        owner=owner,
        description="Owned photo",
        state=AssetState.READY,
        reserved_bytes=1,
        input_bytes=1,
        input_key="storage/internal-owner-key",
    )
    MediaAsset.objects.create(
        owner=outsider,
        description="Other photo",
        state=AssetState.READY,
        reserved_bytes=1,
        input_bytes=1,
        input_key="storage/internal-other-key",
    )

    def login(user):
        client.force_login(user)
        session = client.session
        session[SESSION_GENERATION_KEY] = user.session_generation
        session.save()

    def execute(kind):
        job = claim()
        assert job.kind == kind
        call_command("execute_job", str(job.pk), str(job.lease_token))
        assert finish(job)

    login(owner)
    export = reverse("portability:export")
    assert client.post(export, {"password": token_urlsafe(20)}).status_code == 200
    assert not ExportJob.objects.exists()
    detail = client.post(export, {"password": password}).url
    execute("library-export")
    assert client.get(detail).headers["Content-Type"].startswith("text/html")
    login(outsider)
    assert client.post(detail, {"password": password}).status_code == 404
    login(owner)
    download = client.post(detail, {"password": password})
    assert download["Content-Type"] == "application/json"
    assert download["Content-Disposition"].startswith("attachment;")
    assert "no-store" in download["Cache-Control"]
    payload = download.json()
    assert (
        payload["version"] == 1
        and payload["library"][0]["title"] == "=Personal archive"
    )
    assert [asset["description"] for asset in payload["media"]] == ["Owned photo"]
    assert b"storage/internal" not in download.content
    MediaAsset.objects.filter(owner=owner).update(state=AssetState.DELETING)
    assert client.post(detail, {"password": password}).json()["media"] == []
    saved.delete()
    upload = client.post(
        reverse("portability:import"),
        {
            "source": "json",
            "upload": SimpleUploadedFile("export.json", download.content),
        },
    )
    assert client.post(upload.url).status_code == 302
    execute("library-import")
    restored = owner.saved_items.get()
    assert (restored.note, restored.favourite, restored.visibility) == (
        "Private note",
        True,
        "private",
    )
    ExportJob.objects.filter(owner=owner).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    assert (
        b"download has expired" in client.post(detail, {"password": password}).content
    )
    assert ExportJob.objects.filter(owner=owner, payload__isnull=True).exists()
