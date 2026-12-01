import csv
import io
import json
from uuid import UUID
from zipfile import BadZipFile, ZipFile

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.catalogue.identifiers import Namespace, normalize_identifier
from apps.catalogue.models import ItemKind
from apps.catalogue.services import public_items, resolve_exact
from apps.jobs.services import active_lease, enqueue
from apps.libraries.models import STATE_OPTIONS, SaveState, UserItem
from apps.libraries.services import available_items, save_manual_item

from .models import ImportJob, ImportRow

MAX_BYTES = 512 * 1024
MAX_ROWS = 100
FORMATS = [
    ("text", "Plain text"),
    ("csv", "Lokam CSV"),
    ("json", "Lokam JSON"),
    ("goodreads", "Goodreads CSV"),
    ("letterboxd", "Letterboxd ZIP"),
]
SUPPORTED_KINDS = {ItemKind.BOOK, ItemKind.MOVIE, ItemKind.SHOW, ItemKind.MUSIC_ALBUM}


def _csv(raw, required):
    reader = csv.DictReader(
        io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True
    )
    headers = reader.fieldnames or []
    if not required.issubset(headers) or len(headers) != len(set(headers)):
        raise ValidationError("Unexpected CSV columns.")
    return reader


def _letterboxd(raw):
    with ZipFile(io.BytesIO(raw)) as archive:
        selected = {
            "watched.csv": SaveState.WATCHED,
            "watchlist.csv": SaveState.WANT_WATCH,
        }
        files = [info for info in archive.infolist() if info.filename in selected]
        if (
            not files
            or len(archive.infolist()) > 64
            or len({info.filename for info in files}) != len(files)
            or sum(info.file_size for info in files) > MAX_BYTES
        ):
            raise ValidationError(
                "The archive has no supported files or exceeds import limits."
            )
        for info in files:
            with archive.open(info) as member:
                content = member.read(MAX_BYTES + 1)
            if len(content) > MAX_BYTES:
                raise ValidationError("An archive member exceeds the size limit.")
            for row in _csv(content, {"Name", "Year"}):
                yield {
                    "title": row.get("Name"),
                    "year": row.get("Year"),
                    "kind": ItemKind.MOVIE,
                    "state": selected[info.filename],
                }


def _rows(raw, source, default_kind):
    if source == "text":
        for line in raw.decode("utf-8-sig").splitlines():
            if line.strip():
                yield {"title": line, "kind": default_kind}
    elif source == "json":
        data = json.loads(raw.decode("utf-8-sig"))
        if (
            isinstance(data, dict)
            and data.get("format") == "lokam-export"
            and data.get("version") == 1
        ):
            data = data.get("library")
        if not isinstance(data, list):
            raise ValidationError("The JSON file must contain a list of items.")
        yield from data
    elif source == "csv":
        yield from _csv(raw, {"title", "kind"})
    elif source == "goodreads":
        states = {
            "read": SaveState.READ,
            "to-read": SaveState.WANT_READ,
            "currently-reading": SaveState.SAVED,
        }
        for row in _csv(raw, {"Title", "Exclusive Shelf"}):
            yield {
                "kind": ItemKind.BOOK,
                "title": row.get("Title"),
                "state": states.get(row.get("Exclusive Shelf"), SaveState.SAVED),
                "rating": row.get("My Rating"),
                "isbn": (row.get("ISBN13") or row.get("ISBN") or "").strip(' ="'),
            }
    elif source == "letterboxd":
        yield from _letterboxd(raw)


def _normalize(row):
    if not isinstance(row, dict) or None in row:
        raise ValueError
    title = row.get("title")
    kind = row.get("kind")
    reference = row.get("item_ref") or ""
    if not isinstance(reference, str):
        raise ValueError
    item_ref = str(UUID(reference)) if reference else ""
    if (
        not isinstance(title, str)
        or not title.strip()
        or "\0" in title
        or len(title) > 240
        or kind not in (ItemKind.values if item_ref else SUPPORTED_KINDS)
    ):
        raise ValueError
    title.encode("utf-8")
    state = row.get("state") or SaveState.SAVED
    if state not in [SaveState.SAVED, *STATE_OPTIONS.get(kind, ())]:
        raise ValueError
    year = row.get("year") or None
    rating = row.get("rating") or None
    if year is not None:
        year = int(str(year))
        if not 1 <= year <= 9999:
            raise ValueError
    if rating is not None:
        rating = int(str(rating))
        if not 0 <= rating <= 5:
            raise ValueError
    isbn = row.get("isbn") or ""
    note = row.get("note") or ""
    favourite = row.get("favourite", False)
    if (
        not isinstance(note, str)
        or len(note) > 4000
        or "\0" in note
        or not isinstance(favourite, bool)
    ):
        raise ValueError
    note.encode("utf-8")
    if isbn:
        if kind != ItemKind.BOOK or not isinstance(isbn, str):
            raise ValueError
        isbn = normalize_identifier(Namespace.ISBN, isbn)
    return {
        "title": title.strip(),
        "kind": kind,
        "year": year,
        "state": state,
        "rating": rating or None,
        "isbn": isbn,
        "note": note,
        "favourite": favourite,
        "item_ref": item_ref,
    }


def parse_import(raw, source, default_kind):
    if len(raw) > MAX_BYTES:
        raise ValidationError("The import exceeds 512 KiB.")
    rows = []
    try:
        for number, row in enumerate(_rows(raw, source, default_kind), 1):
            if number > MAX_ROWS:
                raise ValidationError("Import at most 100 rows at a time.")
            try:
                rows.append((_normalize(row), "pending"))
            except (ValueError, TypeError, ValidationError):
                rows.append(({}, "invalid"))
    except (
        UnicodeError,
        csv.Error,
        BadZipFile,
        ValueError,
        RuntimeError,
        NotImplementedError,
        RecursionError,
    ) as exc:
        raise ValidationError(
            "The file could not be read in the selected format."
        ) from exc
    if not rows:
        raise ValidationError("The import contains no rows.")
    return rows


@transaction.atomic
def stage(owner, rows):
    batch = ImportJob.objects.create(owner=owner)
    ImportRow.objects.bulk_create(
        ImportRow(batch=batch, number=number, payload=payload, outcome=outcome)
        for number, (payload, outcome) in enumerate(rows, 1)
    )
    return batch


@transaction.atomic
def confirm(owner, public_id):
    batch = (
        ImportJob.objects.select_for_update()
        .filter(owner=owner, public_id=public_id)
        .first()
    )
    if batch is None:
        return None
    if batch.worker_id is None and batch.rows.filter(outcome="pending").exists():
        batch.worker = enqueue(
            "library-import", batch.pk, f"library-import:{batch.pk}", owner=owner
        )
        batch.save(update_fields=["worker"])
    return batch


def _save_import(owner, data):
    defaults = {
        "state": data["state"],
        "rating": data["rating"],
        "note": data.get("note", ""),
        "favourite": data.get("favourite", False),
    }
    if data.get("item_ref"):
        item = (
            available_items(owner)
            .select_for_update()
            .filter(public_id=data["item_ref"], kind=data["kind"])
            .first()
        )
        if item:
            return UserItem.objects.get_or_create(
                owner=owner, item=item, defaults=defaults
            )
        if data["kind"] not in SUPPORTED_KINDS:
            raise ValidationError("The catalogue reference is no longer available.")
    match = resolve_exact([(Namespace.ISBN, data["isbn"])]) if data["isbn"] else None
    canonical = (
        match
        and match.kind in {ItemKind.BOOK, ItemKind.BOOK_EDITION}
        and public_items().select_for_update().filter(pk=match.pk).exists()
    )
    if canonical:
        return UserItem.objects.get_or_create(
            owner=owner,
            item=match,
            defaults=defaults,
        )
    return save_manual_item(
        owner,
        kind=data["kind"],
        title=data["title"],
        year=data["year"],
        saved_defaults=defaults,
        with_outcome=True,
    )


def run_import(job):
    batch = ImportJob.objects.get(pk=job.object_id, owner_id=job.owner_id, worker=job)
    for pk in batch.rows.filter(outcome="pending").values_list("pk", flat=True):
        with transaction.atomic():
            if not active_lease(job.pk, job.lease_token).select_for_update().exists():
                return
            row = batch.rows.select_for_update().get(pk=pk)
            if row.outcome == "pending":
                try:
                    row.saved, created = _save_import(batch.owner, row.payload)
                except ValidationError:
                    row.outcome = "invalid"
                else:
                    row.outcome = "saved" if created else "existing"
                row.payload = {}
                row.save(update_fields=["saved", "outcome", "payload"])
