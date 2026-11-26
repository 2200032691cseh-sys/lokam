from django import forms

from apps.catalogue.models import ItemKind, normalize_name
from apps.catalogue.services import public_items
from apps.libraries.models import UserItem
from apps.libraries.services import available_items
from apps.media.models import AssetState, MediaAsset

from .models import BucketListItem, Collection
from .services import bucket_targets


class BucketListForm(forms.ModelForm):
    catalogue_id = forms.UUIDField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = BucketListItem
        fields = ["title", "position", "fulfilled", "visibility"]
        labels = {"title": "Custom aspiration"}
        help_texts = {
            "position": "Lower numbers appear first.",
            "fulfilled": "Optional",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.catalogue_item_id:
            self.fields["title"].disabled = True

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        identifier, title = data.get("catalogue_id"), data.get("title")
        if self.instance.pk and identifier:
            self.add_error(
                "title", "Add a new aspiration to choose a different catalogue item."
            )
        elif identifier:
            item = bucket_targets().filter(public_id=identifier).first()
            if item is None or title:
                self.add_error(
                    "title",
                    "Choose one eligible catalogue item or enter a custom aspiration.",
                )
            else:
                self.instance.catalogue_item = item
        elif not (self.instance.catalogue_item_id or title):
            self.add_error("title", "Enter a custom aspiration.")
        return data


class DestinationChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, saved):
        return saved.item.title


class SavedItemChoice(forms.ModelChoiceField):
    def label_from_instance(self, saved):
        return saved.item.title


class CollectionForm(forms.ModelForm):
    class Meta:
        model = Collection
        fields = ["title", "description", "visibility", "cover", "share_cover"]
        help_texts = {
            "visibility": "Visitors also need access to your profile and Collections page.",
            "share_cover": "Show the cover to people who can see the collection.",
        }

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cover"].queryset = MediaAsset.objects.filter(
            owner=owner, state=AssetState.READY
        ).order_by("description", "pk")

    def clean(self):
        data = super().clean()
        if (
            data.get("share_cover")
            and not data.get("cover")
            and "cover" not in self.errors
        ):
            self.add_error("cover", "Choose a cover photo to share.")
        return data


class CollectionEntryForm(forms.Form):
    saved_item = SavedItemChoice(
        queryset=UserItem.objects.none(), required=False, label="Private saved item"
    )
    catalogue_id = forms.UUIDField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["saved_item"].queryset = (
            UserItem.objects.filter(owner=owner, item__in=available_items(owner))
            .select_related("item")
            .order_by("item__title_key", "pk")
        )

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        saved, identifier = data.get("saved_item"), data.get("catalogue_id")
        if bool(saved) == bool(identifier):
            self.add_error("saved_item", "Select one saved or public catalogue item.")
        elif identifier:
            item = public_items().filter(public_id=identifier).first()
            if item is None:
                self.add_error("saved_item", "The catalogue item is unavailable.")
            data["catalogue_item"] = item
        return data


class CatalogueSearchForm(forms.Form):
    query = forms.CharField(label="Find a public catalogue item", max_length=120)

    def clean_query(self):
        return normalize_name(self.cleaned_data["query"])


class TravelCollectionForm(forms.ModelForm):
    destinations = DestinationChoices(
        queryset=UserItem.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Collection
        fields = ["title"]

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        choices = (
            UserItem.objects.filter(
                owner=owner, item__kind=ItemKind.PLACE, item__in=available_items(owner)
            )
            .select_related("item")
            .order_by("item__title_key", "pk")
        )
        self.fields["destinations"].queryset = choices
        if self.instance.pk:
            self.initial["destinations"] = list(
                choices.filter(collectionitem__collection=self.instance)
            )
