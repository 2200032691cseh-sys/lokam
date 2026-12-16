from django import forms

from apps.catalogue.models import ItemKind, normalize_name


class GlobalSearchForm(forms.Form):
    query = forms.CharField(
        label="Search",
        max_length=120,
        widget=forms.TextInput(
            attrs={"list": "search-suggestions", "autocomplete": "off"}
        ),
    )
    scope = forms.ChoiceField(
        label="Search in",
        choices=[
            ("catalogue", "Catalogue"),
            ("library", "My saved items"),
            ("profiles", "Public profiles"),
            ("collections", "Shared collections"),
        ],
        initial="catalogue",
        required=False,
    )
    kind = forms.ChoiceField(
        label="Catalogue type",
        choices=[("", "All types"), *ItemKind.choices],
        required=False,
    )

    def clean_query(self):
        query = self.cleaned_data["query"]
        normalize_name(query)
        return query

    def clean_scope(self):
        return self.cleaned_data["scope"] or "catalogue"
