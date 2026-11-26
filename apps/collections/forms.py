from django import forms

from apps.catalogue.models import ItemKind
from apps.libraries.models import UserItem
from apps.libraries.services import available_items

from .models import Collection


class DestinationChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, saved):
        return saved.item.title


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
