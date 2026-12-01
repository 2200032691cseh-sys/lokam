from dataclasses import asdict

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from apps.catalogue.models import (
    Activity,
    CatalogueItem,
    Concept,
    Cuisine,
    Culture,
    Dish,
    HistoricalEntity,
    ItemKind,
    Language,
    LearningResource,
    MythologicalEntity,
    Place,
    Predicate,
    normalize_name,
)
from apps.catalogue.relationships import supported_public_edges
from apps.catalogue.services import public_items
from apps.core.policies import access_filter, viewer_owns
from apps.integrations.adapters import MUSIC_ENDPOINTS, Candidate
from apps.integrations.persistence import import_candidate
from apps.profiles.models import PageKey
from apps.profiles.services import visible_pages

from .models import UserItem

PAGE_KINDS = {
    PageKey.BOOKS: {ItemKind.BOOK, ItemKind.BOOK_EDITION},
    PageKey.MOVIES: {ItemKind.MOVIE},
    PageKey.TV: {ItemKind.SHOW, ItemKind.SEASON, ItemKind.EPISODE},
    PageKey.MUSIC: {
        ItemKind.MUSIC_ARTIST,
        ItemKind.MUSIC_ALBUM,
        ItemKind.MUSIC_RELEASE,
        ItemKind.MUSIC_RECORDING,
        ItemKind.MUSICAL_WORK,
    },
    PageKey.HISTORY: {ItemKind.HISTORY},
    PageKey.CULTURE: {ItemKind.CULTURE},
    PageKey.TRAVEL: {ItemKind.PLACE},
    PageKey.FOOD: {ItemKind.CUISINE, ItemKind.DISH},
    PageKey.LANGUAGES: {ItemKind.LANGUAGE},
    PageKey.MYTHOLOGY: {ItemKind.MYTHOLOGY},
    PageKey.PHILOSOPHY: {ItemKind.CONCEPT},
    PageKey.ACTIVITIES: {ItemKind.ACTIVITY},
    PageKey.LEARNING: {ItemKind.LEARNING},
}
EXTERNAL_KINDS = {
    ItemKind.BOOK,
    ItemKind.MOVIE,
    ItemKind.SHOW,
    ItemKind.HISTORY,
    ItemKind.PLACE,
    *MUSIC_ENDPOINTS,
}
CANDIDATE_SALT = "lokam.catalogue-candidate"


def available_items(viewer):
    visible = Q(is_public=True, owner__isnull=True)
    if viewer.is_authenticated:
        visible |= Q(owner_id=viewer.pk)
    return CatalogueItem.objects.filter(visible, merged_into__isnull=True)


def local_matches(viewer, query, kind):
    key = normalize_name(query)
    return (
        available_items(viewer)
        .filter(
            Q(title_key__contains=key) | Q(aliases__title_key__contains=key), kind=kind
        )
        .order_by("title_key", "pk")
        .distinct()[:24]
    )


def sign_candidate(owner, candidate):
    return signing.dumps(
        {"owner": owner.pk, "candidate": asdict(candidate)}, salt=CANDIDATE_SALT
    )


@transaction.atomic
def save_signed_candidate(owner, token):
    if len(token) > 5000:
        raise signing.BadSignature
    payload = signing.loads(token, salt=CANDIDATE_SALT, max_age=600)
    if payload.get("owner") != owner.pk:
        raise signing.BadSignature
    item = import_candidate(Candidate(**payload["candidate"]))
    if not item.is_public:
        raise ValidationError("This catalogue record is unavailable.")
    return save_item(owner, item)


@transaction.atomic
def save_item(owner, item, *, defaults=None, with_outcome=False):
    current = CatalogueItem.objects.only("merged_into_id").get(pk=item.pk)
    item = CatalogueItem.objects.select_for_update().get(
        pk=current.merged_into_id or current.pk
    )
    if item.merged_into_id:
        raise ValidationError(
            "This catalogue record changed. Try saving the current entry."
        )
    if item.owner_id != owner.pk and (item.owner_id is not None or not item.is_public):
        raise ValidationError("This catalogue record is unavailable.")
    saved, created = UserItem.objects.get_or_create(
        owner=owner, item=item, defaults=defaults
    )
    return (saved, created) if with_outcome else saved


@transaction.atomic
def save_manual_item(
    owner,
    *,
    kind,
    title,
    year,
    subtype="",
    end_year=None,
    local_name="",
    latitude=None,
    longitude=None,
    saved_defaults=None,
    with_outcome=False,
):
    # Lock the owner so two submissions of the same manual entry reuse one record.
    if (
        not get_user_model()
        .objects.select_for_update()
        .filter(pk=owner.pk, is_active=True)
        .exists()
    ):
        raise ValidationError("This account cannot save items.")
    matches = CatalogueItem.objects.filter(
        owner=owner,
        kind=kind,
        title_key=normalize_name(title),
        year=year,
        subtype=subtype,
    )
    if kind == ItemKind.HISTORY:
        matches = matches.filter(historical_entity__end_year=end_year)
    if kind == ItemKind.CULTURE:
        matches = matches.filter(culture__local_name=local_name)
    if kind == ItemKind.PLACE and latitude is not None:
        matches = matches.filter(place__latitude=latitude, place__longitude=longitude)
    elif kind == ItemKind.PLACE:
        matches = matches.filter(place__latitude__isnull=True)
    item = matches.order_by("pk").first()
    if item is None:
        item = CatalogueItem.objects.create(
            owner=owner, kind=kind, title=title, year=year, subtype=subtype
        )
        if kind == ItemKind.HISTORY:
            HistoricalEntity.objects.create(
                item=item, start_year=year, end_year=end_year
            )
        if kind == ItemKind.CULTURE:
            Culture.objects.create(item=item, local_name=local_name)
    if kind == ItemKind.PLACE:
        Place.objects.get_or_create(
            item=item, defaults={"latitude": latitude, "longitude": longitude}
        )
    if kind == ItemKind.DISH:
        Dish.objects.get_or_create(item=item)
    if kind == ItemKind.CUISINE:
        Cuisine.objects.get_or_create(item=item)
    if kind == ItemKind.LANGUAGE:
        Language.objects.get_or_create(item=item)
    if kind == ItemKind.MYTHOLOGY:
        MythologicalEntity.objects.get_or_create(item=item)
    if kind == ItemKind.CONCEPT:
        Concept.objects.get_or_create(item=item)
    if kind == ItemKind.ACTIVITY:
        Activity.objects.get_or_create(item=item)
    if kind == ItemKind.LEARNING:
        LearningResource.objects.get_or_create(item=item)
    return save_item(owner, item, defaults=saved_defaults, with_outcome=with_outcome)


def page_kind_filter(key):
    eligible = Q(item__kind__in=PAGE_KINDS.get(key, ()))
    if key == PageKey.FOOD:
        eligible |= Q(item__kind=ItemKind.PLACE, item__subtype="restaurant")
    return eligible


def visible_origin_items(profile, viewer):
    eligible = Q(pk__in=[])
    for key in visible_pages(profile, viewer).values_list("key", flat=True):
        eligible |= page_kind_filter(key)
    return eligible


def profile_saves(profile, viewer):
    return UserItem.objects.filter(
        access_filter(viewer, owner_field="owner_id"),
        owner_id=profile.user_id,
        item__in=available_items(viewer),
    )


def favourites(profile, viewer):
    rows = profile_saves(profile, viewer).filter(favourite=True).select_related("item")
    if not viewer_owns(viewer, profile.user_id):
        rows = rows.filter(visible_origin_items(profile, viewer))
    return rows


def page_items(profile, viewer, page):
    relations = ("item", "item__place") if page.key == PageKey.TRAVEL else ("item",)
    return (
        profile_saves(profile, viewer)
        .select_related(*relations)
        .filter(
            page_kind_filter(page.key),
            owner__profile__pages__in=visible_pages(
                profile, viewer, include_disabled_for_owner=True
            ).filter(pk=page.pk),
        )
        .order_by("item__title_key", "pk")
    )


def filter_saved_items(
    rows,
    *,
    state,
    query,
    favourite,
    music_kind="",
    history_type="",
    culture_type=None,
    food_type=None,
    language_type=None,
    mythology_type=None,
    concept_type=None,
    activity_type=None,
    learning_type=None,
):
    if state:
        rows = rows.filter(state=state)
    if favourite:
        rows = rows.filter(favourite=True)
    if music_kind in MUSIC_ENDPOINTS:
        rows = rows.filter(item__kind=music_kind)
    if (
        subtype := history_type
        or culture_type
        or language_type
        or mythology_type
        or concept_type
        or activity_type
        or learning_type
    ):
        rows = rows.filter(item__subtype=subtype)
    if food_type:
        rows = rows.filter(item__kind=food_type)
    if not query:
        return rows
    for filter_value, lookup in (
        (culture_type, "item__culture__local_name__icontains"),
        (food_type, "item__dish__ingredients__icontains"),
        (language_type, "item__language_detail__writing_system__icontains"),
        (mythology_type, "item__mythological_entity__tradition_name__icontains"),
        (concept_type, "item__concept__scope_note__icontains"),
        (activity_type, "item__activity__overview__icontains"),
        (learning_type, "item__learning_resource__summary__icontains"),
    ):
        if filter_value is not None:
            return rows.filter(
                Q(item__title_key__contains=query)
                | Q(item__aliases__title_key__contains=query)
                | Q(**{lookup: query})
            ).distinct()
    names = public_items().filter(title_key__contains=query)
    related = (
        supported_public_edges()
        .filter(
            object__in=names,
            predicate__in=[Predicate.FEATURES_CHARACTER, Predicate.SERIES],
        )
        .values("subject_id")
    )
    return rows.filter(
        Q(item__title_key__contains=query)
        | Q(item__aliases__title_key__contains=query)
        | Q(item__credits__person__item__in=names)
        | Q(item__tags__term__key__contains=query)
        | Q(item__movie__languages__icontains=query)
        | Q(item__movie__countries__icontains=query)
        | Q(item__show__languages__icontains=query)
        | Q(item__show__countries__icontains=query)
        | Q(item__show__characters__character__in=names)
        | Q(item_id__in=related)
    ).distinct()
