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
        label="Historical type",
        required=False,
        choices=[
            ("", "Choose a historical type"),
            *CATALOGUE_SUBTYPES["history"].items(),
        ],
    )
    end_year = forms.IntegerField(
        required=False,
        min_value=-9999,
        max_value=9999,
        help_text="For history only. Use negative years for BCE.",
    )

    def clean_title(self):
        title = self.cleaned_data["title"]
        normalize_name(title)
        return title

    def clean(self):
        data = super().clean()
        if data.get("kind") != ItemKind.HISTORY:
            for name in ("subtype", "end_year"):
                if data.get(name) not in ("", None):
                    self.add_error(name, "This field applies to history only.")
            return data
        if not data.get("subtype") and "subtype" not in self.errors:
            self.add_error("subtype", "Choose a historical type.")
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
        states = [
            SaveState.SAVED,
            *STATE_OPTIONS.get(self.instance.item.kind, [SaveState.INTEREST]),
        ]
        self.fields["state"].choices = [(state.value, state.label) for state in states]
        if self.instance.item.owner_id:
            self.fields["visibility"].choices = [
                (Visibility.PRIVATE, Visibility.PRIVATE.label)
            ]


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

    def clean_query(self):
        query = self.cleaned_data["query"]
        return normalize_name(query) if query else ""
