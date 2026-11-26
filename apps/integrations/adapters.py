import re
from dataclasses import dataclass

from django.core.exceptions import ValidationError

from apps.catalogue.identifiers import Namespace, normalize_identifier
from apps.catalogue.models import ItemKind, SourceProvider

from .http import ProviderUnavailable, get_json

SCREEN_CLASSES = {
    ItemKind.MOVIE: {"Q11424", "Q202866", "Q93204", "Q24862"},
    ItemKind.SHOW: {"Q5398426", "Q1259759", "Q15416"},
}
HISTORY_CLASSES = {
    "Q11514315": "period",
    "Q8432": "civilization",
    "Q417175": "kingdom",
    "Q3024240": "historical-place",
    "Q13418847": "event",
    "Q178561": "event",
    "Q839954": "archaeological-site",
}
DOCUMENTARY_TYPES = {"Q93204", "Q7603925"}
PLACE_CLASSES = {
    "Q6256": "country",
    "Q33506": "museum",
    "Q839954": "archaeological-site",
    "Q515": "city",
    "Q5119": "city",
    "Q3957": "town",
}
MUSIC_ENDPOINTS = {
    ItemKind.MUSIC_ARTIST: ("artist", Namespace.MUSICBRAINZ_ARTIST),
    ItemKind.MUSIC_ALBUM: ("release-group", Namespace.MUSICBRAINZ_GROUP),
    ItemKind.MUSIC_RELEASE: ("release", Namespace.MUSICBRAINZ_RELEASE),
    ItemKind.MUSIC_RECORDING: ("recording", Namespace.MUSICBRAINZ_RECORDING),
    ItemKind.MUSICAL_WORK: ("work", Namespace.MUSICBRAINZ_WORK),
}
MUSIC_USER_AGENT = "Lokam/0.1 (https://github.com/2200032691cseh-sys/lokam)"


@dataclass(frozen=True)
class Candidate:
    provider: str
    namespace: str
    identifier: str
    kind: str
    title: str
    year: int | None
    creators: tuple[str, ...] = ()
    revision: str = ""
    authors: tuple[tuple[str, str], ...] = ()
    subjects: tuple[str, ...] = ()
    qualifier: str = ""
    subtype: str = ""
    end_year: int | None = None
    latitude: float | None = None
    longitude: float | None = None

    @property
    def source_url(self):
        if self.provider == SourceProvider.OPEN_LIBRARY:
            return f"https://openlibrary.org/works/{self.identifier}"
        if self.provider == SourceProvider.MUSICBRAINZ:
            return f"https://musicbrainz.org/{MUSIC_ENDPOINTS[self.kind][0]}/{self.identifier}"
        return f"https://www.wikidata.org/wiki/{self.identifier}"


def _title(value):
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:240]


def _year(value):
    if type(value) is int and 1 <= value <= 9999:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return int(value[:4]) or None
    return None


def _rows(data, key):
    rows = data.get(key)
    if not isinstance(rows, list):
        raise ProviderUnavailable(
            "The provider returned an unexpected catalogue format."
        )
    return [row for row in rows[:10] if isinstance(row, dict)]


def _open_library_row(row):
    title = _title(row.get("title"))
    if not title:
        return None
    try:
        identifier = normalize_identifier(Namespace.OPEN_LIBRARY_WORK, row.get("key"))
    except ValidationError:
        return None
    names = row.get("author_name")
    creators = (
        tuple(filter(None, map(_title, names[:5]))) if isinstance(names, list) else ()
    )
    authors = []
    author_keys = row.get("author_key")
    if (
        isinstance(names, list)
        and isinstance(author_keys, list)
        and len(names) == len(author_keys)
    ):
        for name, key in zip(names[:5], author_keys[:5]):
            if public_name := _title(name):
                try:
                    authors.append(
                        (
                            public_name,
                            normalize_identifier(Namespace.OPEN_LIBRARY_AUTHOR, key),
                        )
                    )
                except ValidationError:
                    continue
    return Candidate(
        SourceProvider.OPEN_LIBRARY,
        Namespace.OPEN_LIBRARY_WORK,
        identifier,
        ItemKind.BOOK,
        title,
        _year(row.get("first_publish_year")),
        creators,
        authors=tuple(authors),
        subjects=tuple(
            label
            for raw in (row.get("subject") or [])[:8]
            if isinstance(raw, str) and (label := _title(raw)[:100])
        )
        if isinstance(row.get("subject"), list)
        else (),
    )


def _object(value):
    return value if isinstance(value, dict) else {}


def _claim_values(entity, property_id):
    entries = _object(entity.get("claims")).get(property_id)
    if not isinstance(entries, list):
        return []
    values = []
    for entry in entries[:80]:
        entry = _object(entry)
        if entry.get("rank") == "deprecated":
            continue
        value = _object(_object(entry.get("mainsnak")).get("datavalue")).get("value")
        if isinstance(value, dict):
            values.append(value)
    return values


def _wikidata_candidate(identifier, entity, kind, fallback_label):
    classes = {
        value.get("id")
        for value in _claim_values(entity, "P31")
        if isinstance(value.get("id"), str)
    }
    labels = _object(entity.get("labels"))
    title = (
        _title(_object(labels.get("en")).get("value"))
        or _title(_object(labels.get("mul")).get("value"))
        or _title(fallback_label)
    )
    subtype = ""
    if kind == ItemKind.HISTORY:
        subtype = next(
            (label for qid, label in HISTORY_CLASSES.items() if qid in classes), ""
        )
        if not subtype and "Q5" in classes and _claim_values(entity, "P570"):
            subtype = "figure"
    if entity.get("id", identifier) != identifier or "missing" in entity:
        return None
    if kind == ItemKind.PLACE:
        subtype = next(
            (label for qid, label in PLACE_CLASSES.items() if qid in classes), ""
        )
        if not title or not subtype:
            return None
        latitude, longitude = _place_coordinates(entity)
        revision = entity.get("lastrevid")
        return Candidate(
            SourceProvider.WIKIDATA,
            Namespace.WIKIDATA,
            identifier,
            kind,
            title,
            None,
            revision=str(revision) if type(revision) is int else "",
            subtype=subtype,
            latitude=latitude,
            longitude=longitude,
        )
    if (
        not title
        or (kind == ItemKind.HISTORY and not subtype)
        or (kind in SCREEN_CLASSES and not classes & SCREEN_CLASSES[kind])
    ):
        return None
    years = []
    properties = (
        ("P580", "P585", "P571", "P569")
        if kind == ItemKind.HISTORY
        else ("P577", "P580", "P571")
    )
    for property_id in properties:
        for value in _claim_values(entity, property_id):
            precision = value.get("precision")
            raw = value.get("time")
            if type(precision) is int and precision >= 9 and isinstance(raw, str):
                if kind == ItemKind.HISTORY:
                    year = _historical_year(raw)
                else:
                    match = re.match(r"^\+([0-9]{4})-", raw)
                    year = _year(int(match[1])) if match else None
                if year is not None:
                    years.append(year)
        if years:
            break
    revision = entity.get("lastrevid")
    end_year = _historical_end(entity) if kind == ItemKind.HISTORY else None
    year = min(years, default=None)
    if kind in SCREEN_CLASSES and (
        classes & DOCUMENTARY_TYPES
        or any(
            isinstance(value.get("id"), str) and value["id"] in DOCUMENTARY_TYPES
            for value in _claim_values(entity, "P136")
        )
    ):
        subtype = "documentary"
    return Candidate(
        SourceProvider.WIKIDATA,
        Namespace.WIKIDATA,
        identifier,
        kind,
        title,
        year,
        revision=str(revision) if type(revision) is int else "",
        subtype=subtype,
        end_year=end_year
        if end_year is None or year is None or end_year >= year
        else None,
    )


def _historical_end(entity):
    for prop in ("P582", "P576", "P570"):
        for value in _claim_values(entity, prop):
            raw = value.get("time")
            precision = value.get("precision")
            if type(precision) is int and precision >= 9 and isinstance(raw, str):
                if (year := _historical_year(raw)) is not None:
                    return year
    return None


def _historical_year(raw):
    match = re.match(r"^([+-])([0-9]{4,})-", raw)
    if match:
        digits = match[2].lstrip("0")
        if 1 <= len(digits) <= 4:
            return -int(digits) if match[1] == "-" else int(digits)
    return None


def _place_coordinates(entity):
    for value in _claim_values(entity, "P625"):
        latitude, longitude = value.get("latitude"), value.get("longitude")
        if (
            value.get("globe")
            in (
                "http://www.wikidata.org/entity/Q2",
                "https://www.wikidata.org/entity/Q2",
            )
            and type(latitude) in (float, int)
            and type(longitude) in (float, int)
            and -90 <= latitude <= 90
            and -180 <= longitude <= 180
        ):
            return round(float(latitude), 5), round(float(longitude), 5)
    return None, None


def _search_wikidata(kind, query, fetch):
    headers = {"User-Agent": "Lokam/0.1"}
    matches = fetch(
        "wikidata-search",
        "/w/api.php",
        params={
            "action": "wbsearchentities",
            "search": query,
            "language": "en",
            "type": "item",
            "limit": 8,
            "format": "json",
        },
        headers=headers,
    )
    keys = {}
    for entry in _rows(matches, "search"):
        try:
            key = normalize_identifier(Namespace.WIKIDATA, entry.get("id"))
        except ValidationError:
            continue
        keys.setdefault(key, entry.get("label"))
    if not keys:
        return []
    entities = fetch_wikidata_entities(keys, fetch=fetch)
    return [
        match
        for key, fallback_label in keys.items()
        if (
            match := _wikidata_candidate(
                key, _object(entities.get(key)), kind, fallback_label
            )
        )
    ]


def fetch_wikidata_entities(ids, *, fetch=get_json):
    keys = list(
        dict.fromkeys(normalize_identifier(Namespace.WIKIDATA, key) for key in ids)
    )
    if not 1 <= len(keys) <= 8:
        raise ValidationError("Query between one and eight Wikidata entity IDs.")
    data = fetch(
        "wikidata-read",
        "/w/api.php",
        params={
            "action": "wbgetentities",
            "ids": "|".join(keys),
            "languages": "en|mul",
            "props": "info|labels|claims",
            "format": "json",
        },
        headers={"User-Agent": "Lokam/0.1"},
    )
    entities = data.get("entities")
    if not isinstance(entities, dict):
        raise ProviderUnavailable("Wikidata did not return structured entity data.")
    return entities


def search_external(kind, query, *, fetch=get_json):
    query = " ".join(query.split())
    if not 1 <= len(query) <= 120:
        raise ValidationError("Enter a search phrase up to 120 characters.")
    if kind == ItemKind.BOOK:
        data = fetch(
            SourceProvider.OPEN_LIBRARY,
            "/search.json",
            params={
                "title": query,
                "fields": "key,title,author_name,author_key,first_publish_year,subject",
                "limit": 10,
            },
            headers={"User-Agent": "Lokam/0.1"},
        )
        return [
            candidate
            for row in _rows(data, "docs")
            if (candidate := _open_library_row(row))
        ]
    if kind in MUSIC_ENDPOINTS:
        return _search_musicbrainz(kind, query, fetch)
    if kind not in {*SCREEN_CLASSES, ItemKind.HISTORY, ItemKind.PLACE}:
        raise ValidationError("External search is unavailable for this catalogue type.")
    return _search_wikidata(kind, query, fetch)


def _search_musicbrainz(kind, query, fetch):
    endpoint, namespace = MUSIC_ENDPOINTS[kind]
    phrase = query.replace("\\", "\\\\").replace('"', '\\"')
    response = fetch(
        SourceProvider.MUSICBRAINZ,
        f"/ws/2/{endpoint}",
        params={"query": f'"{phrase}"', "fmt": "json", "limit": 8},
        headers={"User-Agent": MUSIC_USER_AGENT},
    )
    matches = []
    for row in _rows(response, f"{endpoint}s"):
        title = _title(row.get("name" if kind == ItemKind.MUSIC_ARTIST else "title"))
        if not title:
            continue
        try:
            identifier = normalize_identifier(namespace, row.get("id"))
        except ValidationError:
            continue
        credit = row.get("artist-credit")
        creators = (
            tuple(
                name
                for entry in credit[:8]
                if (name := _title(_object(entry).get("name")))
            )
            if isinstance(credit, list)
            else ()
        )
        value = row.get("first-release-date") or row.get("date")
        year = (
            int(value[:4])
            if isinstance(value, str) and re.match(r"^[0-9]{4}(?:-|$)", value)
            else None
        )
        matches.append(
            Candidate(
                SourceProvider.MUSICBRAINZ,
                namespace,
                identifier,
                kind,
                title,
                year,
                creators,
                qualifier=_title(row.get("disambiguation"))[:160],
            )
        )
    return matches
