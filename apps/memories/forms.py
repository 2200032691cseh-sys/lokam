from django import forms

from apps.libraries.models import UserItem
from apps.libraries.services import available_items
from apps.media.models import AssetState, MediaAsset

from .models import Album, AlbumMedia, Memory, MemoryMedia


class InterestChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, saved):
        return saved.item.title


class AlbumForm(forms.ModelForm):
    class Meta:
        model = Album
        fields = ["title", "description", "position"]
        help_texts = {"position": "Lower numbers appear first."}


class MemoryForm(forms.ModelForm):
    interests = InterestChoices(queryset=UserItem.objects.none(), required=False)
    source_url = forms.URLField(
        label="Source link", required=False, max_length=500, assume_scheme="https"
    )
    occurred_on = forms.DateField(
        label="Date",
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )

    class Meta:
        model = Memory
        fields = [
            "title",
            "kind",
            "story",
            "occurred_on",
            "position",
            "interests",
            "source_url",
            "visibility",
            "share_photos",
        ]
        help_texts = {
            "position": "Lower numbers appear first.",
            "share_photos": "Show attached photos to visitors who can see this memory.",
            "visibility": "Visitors also need access to your Photography & Memories page.",
        }

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["interests"].queryset = (
            UserItem.objects.filter(owner=owner, item__in=available_items(owner))
            .select_related("item")
            .order_by("item__title_key", "pk")
        )


class AlbumPhotoForm(forms.ModelForm):
    class Meta:
        model = AlbumMedia
        fields = ["asset", "caption", "image_description", "position"]
        labels = {"asset": "Uploaded photo"}
        help_texts = {
            "position": "Lower numbers appear first.",
            "image_description": "Leave blank to use the uploaded photo’s description.",
        }

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["asset"].queryset = MediaAsset.objects.filter(
            owner=owner, state=AssetState.READY
        ).order_by("description", "pk")


class MemoryPhotoForm(AlbumPhotoForm):
    class Meta(AlbumPhotoForm.Meta):
        model = MemoryMedia
