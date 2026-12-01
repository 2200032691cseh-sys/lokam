from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.catalogue.models import ItemKind

from .imports import FORMATS, MAX_BYTES, SUPPORTED_KINDS, confirm, parse_import, stage
from .models import ImportJob


class ImportForm(forms.Form):
    source = forms.ChoiceField(label="Format", choices=FORMATS)
    kind = forms.ChoiceField(
        label="Type for plain text",
        choices=[(kind, kind.label) for kind in sorted(SUPPORTED_KINDS)],
        required=False,
        initial=ItemKind.BOOK,
    )
    upload = forms.FileField(required=False, help_text="Up to 512 KiB and 100 rows.")
    text = forms.CharField(
        label="Or paste one title per line",
        required=False,
        max_length=24000,
        widget=forms.Textarea,
    )

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        upload, pasted = data.get("upload"), data.get("text")
        if bool(upload) == bool(pasted) or pasted and data["source"] != "text":
            raise ValidationError("Choose a file or paste plain text.")
        if upload and upload.size > MAX_BYTES:
            raise ValidationError("The import exceeds 512 KiB.")
        raw = upload.read(MAX_BYTES + 1) if upload else pasted.encode("utf-8")
        data["rows"] = parse_import(raw, data["source"], data["kind"] or ItemKind.BOOK)
        return data


def _render(request, context):
    response = render(request, "platform/import.html", context)
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def upload(request):
    form = (
        ImportForm(request.POST, request.FILES)
        if request.method == "POST"
        else ImportForm()
    )
    if form.is_valid():
        batch = stage(request.user, form.cleaned_data["rows"])
        return redirect("portability:import-detail", public_id=batch.public_id)
    return _render(request, {"form": form})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def import_detail(request, public_id):
    if request.method == "POST":
        if confirm(request.user, public_id) is None:
            raise Http404
        return redirect("portability:import-detail", public_id=public_id)
    batch = get_object_or_404(
        ImportJob.objects.select_related("worker"),
        owner=request.user,
        public_id=public_id,
    )
    return _render(
        request,
        {
            "batch": batch,
            "rows": batch.rows.select_related("saved__item"),
            "can_confirm": batch.worker_id is None
            and batch.rows.filter(outcome="pending").exists(),
        },
    )
