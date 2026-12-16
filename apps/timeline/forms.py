from django import forms

from apps.libraries.models import UserItem
from apps.libraries.services import available_items
from apps.memories.models import Memory

from .models import TimelineChapter, TimelineItem


class SavedInterestChoice(forms.ModelChoiceField):
    def label_from_instance(self, saved):
        return saved.item.title


class MemoryChoice(forms.ModelChoiceField):
    def label_from_instance(self, memory):
        return memory.title


class ChapterForm(forms.ModelForm):
    class Meta:
        model = TimelineChapter
        fields = [
            "title",
            "summary",
            "start_date",
            "end_date",
            "position",
            "visibility",
        ]
        widgets = {
            "start_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "end_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }
        help_texts = {"position": "Lower numbers appear first."}

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", "Enter a date on or after the start date.")
        return data


class TimelineItemForm(forms.ModelForm):
    saved_item = SavedInterestChoice(
        queryset=UserItem.objects.none(), required=False, label="Saved interest"
    )
    memory = MemoryChoice(queryset=Memory.objects.none(), required=False)

    class Meta:
        model = TimelineItem
        fields = [
            "kind",
            "title",
            "saved_item",
            "memory",
            "note",
            "occurred_on",
            "position",
            "visibility",
        ]
        widgets = {
            "occurred_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
        }
        labels = {"title": "Custom milestone", "occurred_on": "Date"}
        help_texts = {
            "position": "Lower numbers appear first.",
            "visibility": "Visitors also need access to the chapter and linked record.",
        }

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["saved_item"].queryset = (
            UserItem.objects.filter(owner=owner, item__in=available_items(owner))
            .select_related("item")
            .order_by("item__title_key", "pk")
        )
        self.fields["memory"].queryset = Memory.objects.filter(owner=owner).order_by(
            "position", "pk"
        )

    def clean(self):
        data = super().clean()
        fields = ("title", "saved_item", "memory")
        if (
            not self.errors.keys() & set(fields)
            and sum(bool(data.get(name)) for name in fields) != 1
        ):
            self.add_error(
                "title",
                "Enter a custom milestone or select one saved interest or memory.",
            )
        return data
