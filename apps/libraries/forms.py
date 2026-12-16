from django import forms

from apps.catalogue.models import (
    CatalogueItem,
    ItemKind,
    Predicate,
    TVEpisode,
    TVSeason,
    normalize_name,
)
from apps.catalogue.relationships import supported_public_edges
from apps.catalogue.services import public_items
from apps.catalogue.subtypes import CATALOGUE_SUBTYPES
from apps.core.policies import Visibility
from apps.integrations.adapters import MUSIC_ENDPOINTS

from .models import (
    STATE_OPTIONS,
    BookAnnotation,
    FoodAnnotation,
    LanguageEntry,
    LearningAnnotation,
    MovieAnnotation,
    MusicAnnotation,
    SaveState,
    TVAnnotation,
    UserItem,
)


class SearchForm(forms.Form):
    kind = forms.ChoiceField(choices=ItemKind.choices)
    query = forms.CharField(label="Title", max_length=120)

    def clean_query(self):
        query = self.cleaned_data["query"]
        normalize_name(query)
        return query


class ManualItemForm(forms.Form):
    kind = forms.ChoiceField(choices=ItemKind.choices)
    title = forms.CharField(max_length=240)
    year = forms.IntegerField(required=False, min_value=-9999, max_value=9999)
    subtype = forms.ChoiceField(
        label="Subject type",
        required=False,
        choices=[
            ("", "Choose a subject type"),
            ("History", tuple(CATALOGUE_SUBTYPES["history"].items())),
            ("Culture and Heritage", tuple(CATALOGUE_SUBTYPES["culture"].items())),
            ("Travel", tuple(CATALOGUE_SUBTYPES["place"].items())),
            ("Languages", tuple(CATALOGUE_SUBTYPES["language"].items())),
            ("Learning and Exploration", tuple(CATALOGUE_SUBTYPES["learning"].items())),
            ("Mythology and Folklore", tuple(CATALOGUE_SUBTYPES["mythology"].items())),
            ("Philosophy and Psychology", tuple(CATALOGUE_SUBTYPES["concept"].items())),
            (
                "Activities and Experiences",
                tuple(CATALOGUE_SUBTYPES["activity"].items()),
            ),
        ],
    )
    local_name = forms.CharField(
        label="Name in the local language",
        max_length=240,
        required=False,
        help_text="Optional for Culture and Heritage.",
    )
    end_year = forms.IntegerField(
        required=False,
        min_value=-9999,
        max_value=9999,
        help_text="For history only. Use negative years for BCE.",
    )
    latitude = forms.DecimalField(
        required=False,
        min_value=-90,
        max_value=90,
        max_digits=8,
        decimal_places=5,
        help_text="Optional for destinations.",
    )
    longitude = forms.DecimalField(
        required=False,
        min_value=-180,
        max_value=180,
        max_digits=8,
        decimal_places=5,
        help_text="Optional for destinations.",
    )

    def clean_title(self):
        title = self.cleaned_data["title"]
        normalize_name(title)
        return title

    def clean(self):
        data = super().clean()
        kind = data.get("kind")
        if kind != ItemKind.CULTURE and data.get("local_name"):
            self.add_error("local_name", "This field applies to culture only.")
        if kind in {
            ItemKind.HISTORY,
            ItemKind.CULTURE,
            ItemKind.PLACE,
            ItemKind.LANGUAGE,
            ItemKind.MYTHOLOGY,
            ItemKind.CONCEPT,
            ItemKind.ACTIVITY,
            ItemKind.LEARNING,
        }:
            subtype = data.get("subtype")
            if (
                subtype
                or kind
                in {
                    ItemKind.HISTORY,
                    ItemKind.CULTURE,
                    ItemKind.MYTHOLOGY,
                    ItemKind.CONCEPT,
                    ItemKind.ACTIVITY,
                    ItemKind.LEARNING,
                }
            ) and (
                subtype not in CATALOGUE_SUBTYPES[kind] and "subtype" not in self.errors
            ):
                self.add_error("subtype", "Choose a subject type for this category.")
        elif data.get("subtype"):
            self.add_error(
                "subtype",
                "Choose a subject type supported by the selected category.",
            )
        latitude, longitude = data.get("latitude"), data.get("longitude")
        if kind != ItemKind.PLACE:
            for name, value in (("latitude", latitude), ("longitude", longitude)):
                if value is not None:
                    self.add_error(name, "This field applies to destinations only.")
        elif not self.errors.keys() & {"latitude", "longitude"} and (
            (latitude is None) != (longitude is None)
        ):
            self.add_error(
                "latitude" if latitude is None else "longitude",
                "Enter both coordinates or leave both blank.",
            )
        if kind != ItemKind.HISTORY:
            if data.get("end_year") is not None:
                self.add_error("end_year", "This field applies to history only.")
            return data
        start, end = data.get("year"), data.get("end_year")
        for name, year in (("year", start), ("end_year", end)):
            if year == 0:
                self.add_error(
                    name, "Use a negative year for BCE or a positive year for CE."
                )
        if start is not None and end is not None and end < start:
            self.add_error("end_year", "Enter a year on or after the start year.")
        return data


class ItemSettingsForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        if data.get("feature_on_home") and not data.get("favourite"):
            self.add_error(
                "feature_on_home", "Mark this item as a favourite to feature it."
            )
        return data

    class Meta:
        model = UserItem
        fields = [
            "state",
            "favourite",
            "feature_on_home",
            "rating",
            "note",
            "visibility",
        ]
        widgets = {"note": forms.Textarea(attrs={"rows": 4})}
        help_texts = {
            "note": "Only you can see this note.",
            "rating": "Optional, from 1 to 5.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.item.kind in {
            ItemKind.CULTURE,
            ItemKind.LANGUAGE,
            ItemKind.CONCEPT,
            ItemKind.ACTIVITY,
            ItemKind.LEARNING,
        }:
            self.fields.pop("rating")
        if self.instance.item.kind == ItemKind.ACTIVITY:
            self.fields["note"].label = "Personal memory or note"
        states = [
            SaveState.SAVED,
            *STATE_OPTIONS.get(self.instance.item.kind, [SaveState.INTEREST]),
        ]
        self.fields["state"].choices = [(state.value, state.label) for state in states]
        if self.instance.item.owner_id:
            self.fields["visibility"].choices = [
                (Visibility.PRIVATE, Visibility.PRIVATE.label)
            ]


class LanguageEntryForm(forms.ModelForm):
    url = forms.URLField(
        label="Resource URL",
        required=False,
        max_length=500,
        assume_scheme="https",
    )

    class Meta:
        model = LanguageEntry
        fields = ["kind", "label", "note", "url"]
        labels = {"label": "Word, phrase or resource name"}

    def clean(self):
        data = super().clean()
        kind = data.get("kind")
        if (
            kind
            and "url" not in self.errors
            and (
                bool(data.get("url"))
                != (
                    kind in {LanguageEntry.Kind.DICTIONARY, LanguageEntry.Kind.RESOURCE}
                )
            )
        ):
            self.add_error(
                "url",
                "Enter a URL for a dictionary or learning resource. Leave it blank for words and phrases.",
            )
        return data


class LearningAnnotationForm(forms.ModelForm):
    resource_url = forms.URLField(
        label="Private resource URL",
        required=False,
        max_length=500,
        assume_scheme="https",
    )
    feed_url = forms.URLField(
        label="Private RSS or Atom feed URL",
        required=False,
        max_length=500,
        assume_scheme="https",
    )

    class Meta:
        model = LearningAnnotation
        fields = ["resource_url", "feed_url"]


class FoodAnnotationForm(forms.ModelForm):
    recipe_url = forms.URLField(
        label="Saved recipe URL",
        help_text="Only you can see this link.",
        required=False,
        max_length=500,
        assume_scheme="https",
    )

    class Meta:
        model = FoodAnnotation
        fields = ["ingredients", "flavours", "textures", "recipe_url"]


class BookAnnotationForm(forms.ModelForm):
    class Meta:
        model = BookAnnotation
        fields = [
            "ownership",
            "personal_significance",
            "favourite_passage",
            "passage_citation",
            "favourite_character",
        ]
        widgets = {"personal_significance": forms.Textarea(attrs={"rows": 3})}
        help_texts = {
            "favourite_passage": "Keep quotations short. Your passage stays private."
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        item = self.instance.saved_item.item
        edition = getattr(item, "edition", None)
        work_id = edition.book.item_id if edition else item.pk
        ids = (
            supported_public_edges()
            .filter(subject_id=work_id, predicate=Predicate.FEATURES_CHARACTER)
            .values("object_id")
        )
        self.fields["favourite_character"].queryset = CatalogueItem.objects.filter(
            pk__in=ids
        ).order_by("title_key", "pk")


class MovieAnnotationForm(forms.ModelForm):
    class Meta:
        model = MovieAnnotation
        fields = ["favourite_scene", "favourite_performance", "favourite_dialogue"]
        widgets = {"favourite_scene": forms.Textarea(attrs={"rows": 3})}
        help_texts = {
            "favourite_dialogue": "Keep quotations short. Your dialogue stays private."
        }


class TVAnnotationForm(forms.ModelForm):
    class Meta:
        model = TVAnnotation
        fields = [
            "favourite_seasons",
            "favourite_episodes",
            "favourite_characters",
            "favourite_relationships",
        ]
        widgets = {"favourite_relationships": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        show_id = self.instance.saved_item.item_id
        eligible = public_items()
        seasons = TVSeason.objects.filter(
            show__item_id=show_id, item__in=eligible
        ).select_related("item")
        episodes = TVEpisode.objects.filter(
            season__in=seasons, item__in=eligible
        ).select_related("item")
        characters = eligible.filter(tvshowcharacter__show__item_id=show_id)
        self.fields["favourite_seasons"].queryset = seasons.order_by("number")
        self.fields["favourite_episodes"].queryset = episodes.order_by(
            "season__number", "number", "pk"
        )
        self.fields["favourite_characters"].queryset = characters.order_by(
            "title_key", "pk"
        )


class MusicAnnotationForm(forms.ModelForm):
    class Meta:
        model = MusicAnnotation
        fields = [
            "mood",
            "instruments",
            "languages",
            "musical_tradition",
            "personal_associations",
        ]
        widgets = {"personal_associations": forms.Textarea(attrs={"rows": 3})}


class FavouritesFilterForm(forms.Form):
    kind = forms.ChoiceField(
        label="Type", required=False, choices=[("", "All types"), *ItemKind.choices]
    )
    query = forms.CharField(label="Title", max_length=120, required=False)
    featured = forms.BooleanField(label="Selected for Home only", required=False)
    order = forms.ChoiceField(
        label="Organize by",
        choices=[("title", "Title"), ("type", "Type, then title")],
        required=False,
    )

    def clean_query(self):
        query = self.cleaned_data["query"]
        return normalize_name(query) if query else ""


class LibraryFilterForm(forms.Form):
    state = forms.ChoiceField(required=False, label="Status")
    query = forms.CharField(
        label="Title, author, genre, theme, character or series",
        required=False,
        max_length=120,
    )
    favourite = forms.BooleanField(label="Favourites only", required=False)

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["state"].choices = [
            ("", "All items"),
            *[
                (state.value, state.label)
                for state in STATE_OPTIONS.get(kind, [SaveState.INTEREST])
            ],
        ]
        if kind in {ItemKind.MOVIE, ItemKind.SHOW}:
            self.fields[
                "query"
            ].label = "Title, cast, director, genre, language or country"
        if kind in MUSIC_ENDPOINTS:
            self.fields["query"].label = "Title, artist, composer or subject"
            self.fields["music_kind"] = forms.ChoiceField(
                required=False,
                label="Music type",
                choices=[
                    ("", "All music"),
                    *[
                        (value, name)
                        for value, name in ItemKind.choices
                        if value in MUSIC_ENDPOINTS
                    ],
                ],
            )
        if kind == ItemKind.HISTORY:
            self.fields["query"].label = "Historical title or subject"
            self.fields["history_type"] = forms.ChoiceField(
                required=False,
                label="Historical type",
                choices=[
                    ("", "All historical types"),
                    *CATALOGUE_SUBTYPES["history"].items(),
                ],
            )
        if kind == ItemKind.CULTURE:
            self.fields["query"].label = "Cultural subject or local name"
            self.fields["culture_type"] = forms.ChoiceField(
                required=False,
                label="Cultural type",
                choices=[
                    ("", "All cultural types"),
                    *CATALOGUE_SUBTYPES["culture"].items(),
                ],
            )
        if kind == ItemKind.DISH:
            self.fields["query"].label = "Food, restaurant or ingredient"
            self.fields["food_type"] = forms.ChoiceField(
                required=False,
                label="Food type",
                choices=[
                    ("", "All food and restaurants"),
                    (ItemKind.DISH, "Dish"),
                    (ItemKind.CUISINE, "Cuisine"),
                    (ItemKind.PLACE, "Restaurant"),
                ],
            )
        if kind == ItemKind.LANGUAGE:
            self.fields["query"].label = "Language, script or writing system"
            self.fields["language_type"] = forms.ChoiceField(
                required=False,
                label="Linguistic type",
                choices=[
                    ("", "All language entries"),
                    *CATALOGUE_SUBTYPES["language"].items(),
                ],
            )

        if kind == ItemKind.MYTHOLOGY:
            self.fields["query"].label = "Myth, folklore or tradition"
            self.fields["mythology_type"] = forms.ChoiceField(
                required=False,
                label="Tradition or story type",
                choices=[
                    ("", "All traditions and stories"),
                    *CATALOGUE_SUBTYPES["mythology"].items(),
                ],
            )

        if kind == ItemKind.CONCEPT:
            self.fields["query"].label = "Concept, thinker or question"
            self.fields["concept_type"] = forms.ChoiceField(
                required=False,
                label="Concept type",
                choices=[
                    ("", "All concepts and questions"),
                    *CATALOGUE_SUBTYPES["concept"].items(),
                ],
            )

        if kind == ItemKind.ACTIVITY:
            self.fields["query"].label = "Activity or experience"
            self.fields["activity_type"] = forms.ChoiceField(
                required=False,
                label="Activity type",
                choices=[
                    ("", "All activities and experiences"),
                    *CATALOGUE_SUBTYPES["activity"].items(),
                ],
            )

        if kind == ItemKind.LEARNING:
            self.fields["query"].label = "Resource, subject or question"
            self.fields["learning_type"] = forms.ChoiceField(
                required=False,
                label="Resource type",
                choices=[
                    ("", "All learning types"),
                    *CATALOGUE_SUBTYPES["learning"].items(),
                ],
            )

    def clean_query(self):
        query = self.cleaned_data["query"]
        return normalize_name(query) if query else ""
