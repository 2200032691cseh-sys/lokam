from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef

from apps.catalogue.models import ItemTag, VocabularyTerm
from apps.catalogue.services import public_items

from .models import ExplicitPreference

THEME_LIMIT = 8
THEME_CHOICES = 36


def available_themes():
    tags = ItemTag.objects.filter(term_id=OuterRef("pk"), item__in=public_items())
    return VocabularyTerm.objects.filter(kind=VocabularyTerm.Kind.THEME).filter(
        Exists(tags)
    )


class ThemeChoices(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return obj.label


class InterestForm(forms.Form):
    themes = ThemeChoices(
        queryset=VocabularyTerm.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text=f"Choose up to {THEME_LIMIT} themes.",
    )

    def __init__(self, *args, selected, **kwargs):
        super().__init__(*args, **kwargs)
        available = available_themes()
        featured = available.order_by("key", "pk").values("pk")[:THEME_CHOICES]
        self.fields["themes"].queryset = (
            available.filter(pk__in=featured) | available.filter(pk__in=selected)
        ).order_by("key", "pk")

    def clean_themes(self):
        themes = list(self.cleaned_data["themes"])
        if len(themes) > THEME_LIMIT:
            raise ValidationError(f"Choose up to {THEME_LIMIT} themes.")
        return themes


def theme_preferences(user):
    return ExplicitPreference.objects.filter(
        user=user, preference_type=ExplicitPreference.Type.THEME
    )


@transaction.atomic
def replace_themes(user, themes):
    get_user_model().objects.select_for_update().get(pk=user.pk)
    requested = {theme.pk for theme in themes}
    eligible = set(
        available_themes().filter(pk__in=requested).values_list("pk", flat=True)
    )
    if requested != eligible or len(eligible) > THEME_LIMIT:
        raise ValidationError("The available themes changed. Choose again.")
    current = theme_preferences(user)
    current.exclude(subject_id__in=eligible).delete()
    present = set(current.values_list("subject_id", flat=True))
    ExplicitPreference.objects.bulk_create(
        ExplicitPreference(user=user, subject_id=subject_id)
        for subject_id in sorted(eligible - present)
    )
