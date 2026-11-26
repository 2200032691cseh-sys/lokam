import unicodedata
import uuid

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.core.links import validate_web_link, web_link

from .identifiers import Namespace, normalize_identifier
from .subtypes import subtype_label


def normalize_name(value):
    normalized = unicodedata.normalize("NFKC", value).casefold()
    key = " ".join(normalized.split())
    if not key or len(key) > 480:
        raise ValidationError("Enter a name with a searchable length.")
    return key


class ItemKind(models.TextChoices):
    BOOK = "book", "Book"
    BOOK_EDITION = "book-edition", "Book edition"
    MOVIE = "movie", "Movie"
    SHOW = "tv-show", "TV show"
    SEASON = "tv-season", "TV season"
    EPISODE = "tv-episode", "TV episode"
    PERSON = "person", "Person"
    MUSIC_ARTIST = "music-artist", "Music artist"
    MUSIC_ALBUM = "music-album", "Music album"
    MUSIC_RELEASE = "music-release", "Music release"
    MUSIC_RECORDING = "music-recording", "Music recording"
    MUSICAL_WORK = "musical-work", "Musical work"
    HISTORY = "history", "Historical subject"
    CULTURE = "culture", "Culture or heritage"
    PLACE = "place", "Place"
    CUISINE = "cuisine", "Cuisine"
    DISH = "dish", "Dish"
    LANGUAGE = "language", "Language"
    MYTHOLOGY = "mythology", "Mythology or folklore"
    CONCEPT = "concept", "Concept"
    ACTIVITY = "activity", "Activity or experience"
    LEARNING = "learning", "Learning resource"
    CHARACTER = "character", "Character"
    SERIES = "series", "Series or franchise"


class CatalogueItem(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(max_length=24, choices=ItemKind.choices)
    subtype = models.SlugField(max_length=48, blank=True)
    title = models.CharField(max_length=240)
    title_key = models.CharField(max_length=480, editable=False)
    description = models.TextField(max_length=4000, blank=True)
    language = models.CharField(max_length=24, blank=True)
    year = models.SmallIntegerField(null=True, blank=True)
    is_public = models.BooleanField(default=False)
    merged_into = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="merged_duplicates",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True
    )

    def __str__(self):
        return self.title

    def subtype_label(self):
        return subtype_label(self.kind, self.subtype)

    class Meta:
        indexes = [
            GinIndex(
                fields=["title_key"],
                opclasses=["gin_trgm_ops"],
                name="catalogue_title_trgm_idx",
            ),
            GinIndex(
                SearchVector("title_key", config="simple"),
                name="catalogue_title_fts_idx",
            ),
            models.Index(
                fields=["title_key", "id"],
                name="catalogue_public_title_idx",
                condition=models.Q(is_public=True, owner__isnull=True),
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(merged_into__isnull=True)
                | (Q(owner__isnull=True) & ~Q(pk=models.F("merged_into_id"))),
                name="catalogue_valid_merge_redirect",
            ),
            models.CheckConstraint(
                condition=models.Q(kind__in=ItemKind.values),
                name="catalogue_valid_kind",
            ),
            models.CheckConstraint(
                condition=models.Q(owner__isnull=True) | models.Q(is_public=False),
                name="catalogue_custom_never_public",
            ),
            models.CheckConstraint(
                condition=~Q(kind=ItemKind.CULTURE, subtype="personal-heritage")
                | Q(owner__isnull=False),
                name="catalogue_heritage_requires_owner",
            ),
        ]

    def save(self, *args, **kwargs):
        self.title_key = normalize_name(self.title)
        if (
            kwargs.get("update_fields") is not None
            and "title" in kwargs["update_fields"]
        ):
            kwargs["update_fields"] = {*kwargs["update_fields"], "title_key"}
        super().save(*args, **kwargs)


class CatalogueMergeAudit(models.Model):
    source = models.OneToOneField(
        CatalogueItem, on_delete=models.PROTECT, related_name="merge_record"
    )
    target = models.ForeignKey(
        CatalogueItem, on_delete=models.PROTECT, related_name="merge_history"
    )
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)


class CatalogueAlias(models.Model):
    item = models.ForeignKey(
        CatalogueItem, on_delete=models.CASCADE, related_name="aliases"
    )
    title = models.CharField(max_length=240)
    title_key = models.CharField(max_length=480, editable=False)
    language = models.CharField(max_length=24, blank=True)

    class Meta:
        indexes = [
            GinIndex(
                fields=["title_key"],
                opclasses=["gin_trgm_ops"],
                name="catalogue_alias_trgm_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["item", "language", "title_key"], name="catalogue_unique_alias"
            )
        ]

    def save(self, *args, **kwargs):
        self.title_key = normalize_name(self.title)
        if (
            kwargs.get("update_fields") is not None
            and "title" in kwargs["update_fields"]
        ):
            kwargs["update_fields"] = {*kwargs["update_fields"], "title_key"}
        super().save(*args, **kwargs)


class Book(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="book"
    )


class BookEdition(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="edition"
    )
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="editions")
    publisher = models.CharField(max_length=180, blank=True)
    format = models.CharField(max_length=80, blank=True)
    publication_label = models.CharField(max_length=80, blank=True)


class Movie(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="movie"
    )
    release_date = models.DateField(null=True, blank=True)
    countries = models.CharField(max_length=240, blank=True)
    languages = models.CharField(max_length=240, blank=True)


class TVShow(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="show"
    )
    premiere_date = models.DateField(null=True, blank=True)
    countries = models.CharField(max_length=240, blank=True)
    languages = models.CharField(max_length=240, blank=True)


class TVSeason(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="season"
    )
    show = models.ForeignKey(TVShow, on_delete=models.PROTECT, related_name="seasons")
    number = models.PositiveSmallIntegerField()
    premiere_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return self.item.title

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["show", "number"], name="catalogue_season_number"
            )
        ]


class TVEpisode(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="episode"
    )
    season = models.ForeignKey(
        TVSeason, on_delete=models.PROTECT, related_name="episodes"
    )
    number = models.PositiveSmallIntegerField(null=True, blank=True)
    air_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return self.item.title

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["season", "number"], name="catalogue_episode_number"
            )
        ]


class TVShowCharacter(models.Model):
    show = models.ForeignKey(
        TVShow, on_delete=models.CASCADE, related_name="characters"
    )
    character = models.ForeignKey(CatalogueItem, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["show", "character"], name="catalogue_show_character"
            )
        ]


class MusicArtist(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="music_artist"
    )
    artist_type = models.CharField(max_length=60, blank=True)


class MusicAlbum(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="music_album"
    )
    release_type = models.CharField(max_length=60, blank=True)


class MusicRelease(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="music_release"
    )
    album = models.ForeignKey(
        MusicAlbum,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="releases",
    )
    release_date = models.CharField(max_length=24, blank=True)
    country = models.CharField(max_length=24, blank=True)


class MusicalWork(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="musical_work"
    )


class MusicRecording(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="music_recording"
    )
    work = models.ForeignKey(
        MusicalWork,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recordings",
    )
    duration_ms = models.PositiveIntegerField(null=True, blank=True)


class MusicLink(models.Model):
    item = models.ForeignKey(
        CatalogueItem, on_delete=models.CASCADE, related_name="music_links"
    )
    service = models.CharField(max_length=40)
    url = models.URLField(max_length=500)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["item", "url"], name="catalogue_unique_music_link"
            )
        ]


class HistoricalEntity(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="historical_entity"
    )
    start_year = models.SmallIntegerField(null=True, blank=True)
    end_year = models.SmallIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(start_year__isnull=True)
                | Q(end_year__isnull=True)
                | Q(start_year__lte=models.F("end_year")),
                name="catalogue_historical_year_order",
            )
        ]


class Culture(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="culture"
    )
    local_name = models.CharField(max_length=240, blank=True)


class Place(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="place"
    )
    latitude = models.DecimalField(
        max_digits=8, decimal_places=5, null=True, blank=True
    )
    longitude = models.DecimalField(
        max_digits=8, decimal_places=5, null=True, blank=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(latitude__isnull=True, longitude__isnull=True)
                | Q(
                    latitude__isnull=False,
                    longitude__isnull=False,
                    latitude__range=(-90, 90),
                    longitude__range=(-180, 180),
                ),
                name="catalogue_place_valid_coordinates",
            ),
        ]


class Cuisine(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="cuisine"
    )
    regional_tradition = models.CharField(max_length=400, blank=True)


class Dish(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="dish"
    )
    ingredients = models.CharField(max_length=600, blank=True)
    flavours = models.CharField(max_length=300, blank=True)
    textures = models.CharField(max_length=300, blank=True)


class Language(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="language_detail"
    )
    writing_system = models.CharField(max_length=240, blank=True)
    script_sample = models.CharField(max_length=300, blank=True)


class MythologicalEntity(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="mythological_entity"
    )
    tradition_name = models.CharField(max_length=240, blank=True)


class Concept(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="concept"
    )
    scope_note = models.CharField(max_length=500, blank=True)


class Activity(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="activity"
    )
    overview = models.CharField(max_length=500, blank=True)


class LearningResource(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="learning_resource"
    )
    summary = models.CharField(max_length=500, blank=True)
    resource_url = models.URLField(
        max_length=500, blank=True, validators=[validate_web_link]
    )
    feed_url = models.URLField(
        max_length=500, blank=True, validators=[validate_web_link]
    )

    @property
    def resource_link(self):
        return web_link(self.resource_url)

    @property
    def feed_link(self):
        return web_link(self.feed_url)


class Person(models.Model):
    item = models.OneToOneField(
        CatalogueItem, on_delete=models.CASCADE, related_name="person"
    )

    def clean(self):
        if self.item_id and self.item.kind not in {
            ItemKind.PERSON,
            ItemKind.MUSIC_ARTIST,
        }:
            raise ValidationError(
                {"item": "A person requires a person or artist catalogue item."}
            )


class ItemPersonRole(models.Model):
    class Role(models.TextChoices):
        AUTHOR = "author", "Author"
        EDITOR = "editor", "Editor"
        DIRECTOR = "director", "Director"
        WRITER = "writer", "Writer"
        CREATOR = "creator", "Creator"
        ACTOR = "actor", "Cast"
        COMPOSER = "composer", "Composer"
        PERFORMER = "performer", "Performer"
        TRANSLATOR = "translator", "Translator"

    item = models.ForeignKey(
        CatalogueItem, on_delete=models.CASCADE, related_name="credits"
    )
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="credits")
    role = models.CharField(max_length=12, choices=Role.choices)
    detail = models.CharField(max_length=160, blank=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["item", "person", "role", "detail"],
                name="catalogue_unique_credit",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    role__in=[
                        "author",
                        "editor",
                        "director",
                        "writer",
                        "creator",
                        "actor",
                        "composer",
                        "performer",
                        "translator",
                    ]
                ),
                name="catalogue_valid_role",
            ),
        ]


class VocabularyTerm(models.Model):
    class Kind(models.TextChoices):
        GENRE = "genre", "Genre"
        THEME = "theme", "Theme"
        TAG = "tag", "Tag"

    kind = models.CharField(max_length=5, choices=Kind.choices)
    label = models.CharField(max_length=160)
    key = models.CharField(max_length=480, editable=False)

    class Meta:
        indexes = [
            GinIndex(
                fields=["key"],
                opclasses=["gin_trgm_ops"],
                name="catalogue_term_trgm_idx",
            )
        ]
        ordering = ["kind", "label", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "key"], name="catalogue_unique_term"
            ),
            models.CheckConstraint(
                condition=models.Q(kind__in=["genre", "theme", "tag"]),
                name="catalogue_valid_term_kind",
            ),
        ]

    def save(self, *args, **kwargs):
        self.key = normalize_name(self.label)
        if (
            kwargs.get("update_fields") is not None
            and "label" in kwargs["update_fields"]
        ):
            kwargs["update_fields"] = {*kwargs["update_fields"], "key"}
        super().save(*args, **kwargs)


class ItemTag(models.Model):
    item = models.ForeignKey(
        CatalogueItem, on_delete=models.CASCADE, related_name="tags"
    )
    term = models.ForeignKey(VocabularyTerm, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["item", "term"], name="catalogue_unique_item_term"
            )
        ]


class ExternalIdentifier(models.Model):
    item = models.ForeignKey(
        CatalogueItem, on_delete=models.CASCADE, related_name="external_ids"
    )
    namespace = models.CharField(
        max_length=16, choices=[(value.value, value.name) for value in Namespace]
    )
    value = models.CharField(max_length=40)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["namespace", "value"], name="catalogue_unique_external_id"
            ),
            models.CheckConstraint(
                condition=models.Q(namespace__in=[value.value for value in Namespace]),
                name="catalogue_valid_external_namespace",
            ),
        ]

    def save(self, *args, **kwargs):
        self.value = normalize_identifier(self.namespace, self.value)
        super().save(*args, **kwargs)


class SourceProvider(models.TextChoices):
    OPEN_LIBRARY = "open-library", "Open Library"
    TMDB = "tmdb", "TMDB"
    TVMAZE = "tvmaze", "TVmaze"
    WIKIDATA = "wikidata", "Wikidata"
    MUSICBRAINZ = "musicbrainz", "MusicBrainz"
    WIKIMEDIA = "wikimedia", "Wikimedia"
    MANUAL = "manual", "Manual source"


class CatalogueSource(models.Model):
    item = models.ForeignKey(
        CatalogueItem, on_delete=models.CASCADE, related_name="sources"
    )
    provider = models.CharField(max_length=16, choices=SourceProvider.choices)
    reference = models.CharField(max_length=140)
    revision = models.CharField(max_length=80)
    source_url = models.URLField(max_length=500)
    licence = models.CharField(max_length=120, blank=True)
    fields = models.JSONField(default=list)
    retrieved_at = models.DateTimeField(auto_now_add=True)
    show_credit = models.BooleanField(default=False)
    export_allowed = models.BooleanField(default=False)

    class Meta:
        ordering = ["provider", "-retrieved_at", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["item", "provider", "reference", "revision"],
                name="catalogue_unique_source_revision",
            ),
            models.CheckConstraint(
                condition=models.Q(provider__in=SourceProvider.values),
                name="catalogue_valid_source",
            ),
        ]


class Predicate(models.TextChoices):
    ADAPTED_FROM = "adapted-from", "Adapted from"
    WRITTEN_BY = "written-by", "Written by"
    DIRECTED_BY = "directed-by", "Directed by"
    CREATED_BY = "created-by", "Created by"
    COMPOSED_BY = "composed-by", "Composed by"
    PERFORMED_BY = "performed-by", "Performed by"
    FEATURES_CHARACTER = "features-character", "Features character"
    DEPICTS_FIGURE = "depicts-figure", "Depicts historical figure"
    DEPICTS_EVENT = "depicts-event", "Depicts historical event"
    SET_IN = "set-in", "Set in"
    SET_DURING = "set-during", "Set during"
    CULTURE = "associated-culture", "Associated with culture"
    LANGUAGE = "associated-language", "Associated with language"
    SOUNDTRACK = "soundtrack-of", "Soundtrack of"
    SERIES = "part-of-series", "Part of series"
    FRANCHISE = "part-of-franchise", "Part of franchise"
    MYTHOLOGY = "associated-mythology", "Associated with mythology"
    TRADITION_PLACE = "tradition-place", "Place associated in the tradition"
    TRADITION_CONTEXT = "tradition-context", "Related historical context"
    INFLUENCED_BY = "influenced-by", "Influenced by"
    LOCATED_IN = "located-in", "Located in"
    CUISINE = "associated-cuisine", "Associated with cuisine"
    SUBJECT = "shares-subject", "Shares subject"
    THEME = "shares-theme", "Shares theme"


class CatalogueRelationship(models.Model):
    subject = models.ForeignKey(
        CatalogueItem, on_delete=models.CASCADE, related_name="outgoing_edges"
    )
    object = models.ForeignKey(
        CatalogueItem, on_delete=models.CASCADE, related_name="incoming_edges"
    )
    predicate = models.CharField(max_length=24, choices=Predicate.choices)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["object", "predicate"], name="catalogue_edge_reverse_idx"
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["subject", "predicate", "object"], name="catalogue_unique_edge"
            ),
            models.CheckConstraint(
                condition=~Q(subject=models.F("object")), name="catalogue_no_self_edge"
            ),
            models.CheckConstraint(
                condition=Q(predicate__in=Predicate.values), name="catalogue_known_edge"
            ),
        ]


class RelationshipEvidence(models.Model):
    edge = models.ForeignKey(
        CatalogueRelationship, on_delete=models.CASCADE, related_name="evidence"
    )
    source = models.ForeignKey(CatalogueSource, on_delete=models.CASCADE)
    statement_id = models.CharField(max_length=100)
    reference_url = models.URLField(max_length=500, blank=True)
    qualifiers = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["edge", "source", "statement_id"],
                name="catalogue_unique_edge_evidence",
            )
        ]
