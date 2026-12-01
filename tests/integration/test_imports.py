import io
from zipfile import ZipFile

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import ItemKind
from apps.jobs.services import claim, finish
from apps.portability import imports
from apps.portability.imports import MAX_BYTES, parse_import
from apps.portability.models import ImportJob


def test_lok_055_parses_supported_formats_without_activity_dates():
    rows = parse_import(
        b"Title,Exclusive Shelf,My Rating,Date Read\nExample,read,4,2020/01/01\n",
        "goodreads",
        ItemKind.BOOK,
    )
    assert rows[0][0]["rating"] == 4
    assert "2020" not in str(rows)
    archive = io.BytesIO()
    with ZipFile(archive, "w") as bundle:
        bundle.writestr("watchlist.csv", "Date,Name,Year\n2020-01-01,Example,1998")
        bundle.writestr(
            "deleted/watched.csv", "Date,Name,Year\n2015-01-01,Discarded,1999"
        )
    rows = parse_import(archive.getvalue(), "letterboxd", ItemKind.MOVIE)
    assert [(row["title"], row["year"], row["state"]) for row, _ in rows] == [
        ("Example", 1998, "want-watch")
    ]
    assert (
        parse_import(b"title,kind\nSome book,book\n", "csv", ItemKind.BOOK)[0][1]
        == "pending"
    )
    with pytest.raises(ValidationError):
        parse_import(b"x" * (MAX_BYTES + 1), "text", ItemKind.BOOK)
    with pytest.raises(ValidationError):
        parse_import(b"not an archive", "letterboxd", ItemKind.MOVIE)


@pytest.mark.django_db
def test_lok_055_owner_preview_worker_retry_and_private_saves(client, monkeypatch):
    users = get_user_model()
    owner, other = [
        users.objects.create_user(
            username=name, email=f"{name}@example.test", email_verified=True
        )
        for name in ("owner", "other")
    ]

    def login(user):
        client.force_login(user)
        session = client.session
        session[SESSION_GENERATION_KEY] = user.session_generation
        session.save()

    login(owner)
    upload = reverse("portability:import")
    response = client.post(
        upload,
        {
            "source": "json",
            "upload": SimpleUploadedFile(
                "library.json",
                b'[{"title":"A film","kind":"movie","state":"watched","rating":4},{"title":"A film","kind":"movie","rating":2},{"title":"Invalid","kind":"bogus"}]',
            ),
        },
    )
    assert response.status_code == 302
    preview = response.url
    assert owner.saved_items.count() == 0
    login(other)
    assert client.get(preview).status_code == 404
    assert client.post(preview).status_code == 404
    login(owner)
    assert b"A film" in client.get(preview).content
    for _ in range(2):
        assert client.post(preview).status_code == 302
    job = claim()
    assert job and job.kind == "library-import"
    original = imports._save_import

    def interrupt_second(user, data):
        if data["rating"] == 2:
            raise RuntimeError("simulated interruption")
        return original(user, data)

    with monkeypatch.context() as patch:
        patch.setattr(imports, "_save_import", interrupt_second)
        with pytest.raises(CommandError, match="Job handler failed"):
            call_command("execute_job", str(job.pk), str(job.lease_token))
    assert owner.saved_items.count() == 1
    for _ in range(2):
        call_command("execute_job", str(job.pk), str(job.lease_token))
    assert finish(job)
    saved = owner.saved_items.get()
    assert (saved.visibility, saved.rating, saved.state) == ("private", 4, "watched")
    assert not saved.item.is_public
    rows = ImportJob.objects.get(owner=owner).rows
    assert list(rows.values_list("outcome", flat=True)) == [
        "saved",
        "existing",
        "invalid",
    ]
    assert list(rows.values_list("payload", flat=True)) == [{}, {}, {}]
