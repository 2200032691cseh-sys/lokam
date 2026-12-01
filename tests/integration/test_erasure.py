from secrets import token_urlsafe

import pytest
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind
from apps.jobs.services import claim, enqueue, finish
from apps.libraries.services import save_item
from apps.media.models import MediaAsset
from apps.media.services import private_storage
from apps.moderation.models import Report
from apps.portability.models import ErasureMarker


@pytest.mark.django_db
def test_lok_057_freeze_retry_and_restore_replay(
    client, settings, tmp_path, monkeypatch
):
    settings.STORAGES = {
        **settings.STORAGES,
        **{
            name: {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": tmp_path / name},
            }
            for name in ("private", "erasure")
        },
    }
    password = token_urlsafe(20)
    users = get_user_model()
    user = users.objects.create_user(
        username="owner",
        email="owner@example.test",
        email_verified=True,
        password=password,
    )
    other = users.objects.create_user(
        username="other",
        email="other@example.test",
        email_verified=True,
        password=password,
    )
    subject = user.erasure_id
    item = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="Shared book", is_public=True
    )
    save_item(user, item)
    save_item(other, item)
    report = Report.objects.create(
        reporter=user,
        target_user=other,
        category="spam",
        evidence="Reporter supplied data",
    )

    def make_asset(owner, key):
        private_storage().save(key, ContentFile(b"test fixture"))
        MediaAsset.objects.create(
            owner=owner,
            description="Image",
            reserved_bytes=12,
            input_bytes=12,
            input_key=key,
        )

    make_asset(user, "fixture/first.bin")
    make_asset(user, "fixture/second.bin")
    make_asset(other, "fixture/other.bin")
    enqueue("library-export", 1, "test-frozen-export", owner=user)
    client.force_login(user)
    session = client.session
    session[SESSION_GENERATION_KEY] = user.session_generation
    session.save()
    erase = reverse("portability:erase")
    assert client.post(erase, {"password": password}).status_code == 200
    assert not ErasureMarker.objects.exists()
    assert client.post(erase, {"password": password, "confirm": "on"}).url == reverse(
        "portability:erasure-received"
    )
    user.refresh_from_db()
    assert not user.is_active and user.session_generation == 1
    assert client.get(erase).status_code == 302
    job = claim()
    assert job.kind == "account-erasure"
    storage = private_storage()
    original_delete = storage.delete

    def fail_second(key):
        if key.endswith("second.bin"):
            raise OSError("simulated object store interruption")
        original_delete(key)

    with monkeypatch.context() as patch:
        patch.setattr(storage, "delete", fail_second)
        with pytest.raises(CommandError, match="Job handler failed"):
            call_command("execute_job", str(job.pk), str(job.lease_token))
    assert users.objects.filter(erasure_id=subject).exists()
    assert not storage.exists("fixture/first.bin")
    call_command("execute_job", str(job.pk), str(job.lease_token))
    assert finish(job)
    assert not users.objects.filter(erasure_id=subject).exists()
    report.refresh_from_db()
    assert report.reporter_id is None and not report.evidence
    assert other.saved_items.filter(item=item).exists() and storage.exists(
        "fixture/other.bin"
    )

    ErasureMarker.objects.filter(subject=subject).delete()
    restored = users.objects.create_user(
        username="owner", email="owner@example.test", erasure_id=subject
    )
    make_asset(restored, "fixture/first.bin")
    with pytest.raises(CommandError, match="Use --apply"):
        call_command("replay_erasure_journal")
    for _ in range(2):
        call_command("replay_erasure_journal", apply=True)
    assert not users.objects.filter(erasure_id=subject).exists()
    assert not storage.exists("fixture/first.bin")
    assert ErasureMarker.objects.get(subject=subject).completed_at
