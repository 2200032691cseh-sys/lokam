from datetime import timedelta
from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.db import transaction
from django.utils import timezone

from apps.jobs.models import BackgroundJob
from apps.jobs.services import active_lease, enqueue
from apps.media.services import private_storage
from apps.moderation.models import ModerationAction, Report

from .models import ErasureMarker


def _journal():
    return storages["erasure"]


def _journal_request(subject):
    key = f"{subject.hex}.erasure"
    journal = _journal()
    if journal.exists(key):
        return
    written = journal.save(key, ContentFile(subject.hex.encode("ascii")))
    if written != key:
        journal.delete(written)
        if not journal.exists(key):
            raise OSError("Could not preserve the erasure request.")


def _freeze(user):
    if user.is_active:
        user.is_active = False
        user.session_generation += 1
        user.save(update_fields=["is_active", "session_generation"])


@transaction.atomic
def request_erasure(owner):
    user = get_user_model().objects.select_for_update().get(pk=owner.pk)
    _journal_request(user.erasure_id)
    marker, _ = ErasureMarker.objects.get_or_create(subject=user.erasure_id)
    _freeze(user)
    job = enqueue("account-erasure", marker.pk, f"account-erasure:{marker.pk}")
    if BackgroundJob.objects.filter(
        owner=user, state=BackgroundJob.State.RUNNING
    ).exists():
        BackgroundJob.objects.filter(pk=job.pk, attempts=0).update(
            available_at=timezone.now() + timedelta(seconds=120)
        )
    return marker


def _delete_objects(owner):
    for asset in owner.assets.select_for_update().iterator():
        keys = set(asset.pending_keys)
        keys.update(variant["key"] for variant in asset.variants.values())
        if asset.input_key:
            keys.add(asset.input_key)
        for key in sorted(keys):
            private_storage().delete(key)


@transaction.atomic
def _erase(subject):
    marker, _ = ErasureMarker.objects.get_or_create(subject=subject)
    owner = (
        get_user_model().objects.select_for_update().filter(erasure_id=subject).first()
    )
    if owner:
        _delete_objects(owner)
        Report.objects.filter(reporter=owner).update(evidence="")
        ModerationAction.objects.filter(actor=owner).update(reason="")
        owner.delete()
    if marker.completed_at is None:
        marker.completed_at = timezone.now()
        marker.save(update_fields=["completed_at"])


def run_erasure(job):
    marker = ErasureMarker.objects.get(pk=job.object_id)
    with transaction.atomic():
        if active_lease(job.pk, job.lease_token).select_for_update().exists():
            _erase(marker.subject)


def replay_erasure_journal():
    journal = _journal()
    _, files = journal.listdir("")
    subjects = []
    for name in files:
        if not name.endswith(".erasure"):
            continue
        subject = UUID(hex=name.removesuffix(".erasure"))
        if name != f"{subject.hex}.erasure":
            raise ValueError("The erasure journal has an invalid identifier.")
        with journal.open(name, "rb") as entry:
            if entry.read(33) != subject.hex.encode("ascii"):
                raise ValueError("The erasure journal has an invalid marker.")
        subjects.append(subject)
    for subject in subjects:
        _erase(subject)
    return len(subjects)
