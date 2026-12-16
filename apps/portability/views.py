from django import forms
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from apps.accounts.services import allow_auth_attempt
from apps.catalogue.models import ItemKind

from .erasure import request_erasure
from .exports import downloadable_payload, queue_export
from .imports import FORMATS, MAX_BYTES, SUPPORTED_KINDS, confirm, parse_import, stage
from .models import ExportJob, ImportJob


class PasswordForm(forms.Form):
    password = forms.CharField(
        label="Current password",
        max_length=1024,
        strip=False,
        widget=forms.PasswordInput,
    )


class ErasureForm(PasswordForm):
    confirm = forms.BooleanField(
        label="Permanently delete my account and personal records"
    )


@never_cache
@login_required
@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def erase_account(request):
    form = ErasureForm(request.POST if request.method == "POST" else None)
    if _reauthenticate(request, form):
        try:
            request_erasure(request.user)
        except OSError:
            form.add_error(
                None, "The deletion request could not be recorded. Try again later."
            )
        else:
            logout(request)
            return redirect("portability:erasure-received")
    response = render(request, "platform/erasure.html", {"form": form})
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@never_cache
@require_http_methods(["GET", "HEAD"])
def erasure_received(request):
    return render(request, "platform/erasure.html")


def _reauthenticate(request, form):
    if not form.is_valid():
        return False
    user = request.user
    if allow_auth_attempt(
        request, "portability-reauth", user.email
    ) and user.check_password(form.cleaned_data["password"]):
        return True
    form.add_error("password", "Enter your current password or try again later.")
    return False


def _export_page(request, context):
    response = render(request, "platform/export.html", context)
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@never_cache
@login_required
@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def exports(request):
    form = PasswordForm(request.POST if request.method == "POST" else None)
    if _reauthenticate(request, form):
        export = queue_export(request.user)
        return redirect("portability:export-detail", public_id=export.public_id)
    return _export_page(
        request,
        {
            "form": form,
            "exports": ExportJob.objects.filter(owner=request.user).order_by("-pk")[
                :24
            ],
        },
    )


@never_cache
@login_required
@sensitive_post_parameters("password")
@require_http_methods(["GET", "POST"])
def export_detail(request, public_id):
    export = get_object_or_404(
        ExportJob.objects.select_related("worker"),
        owner=request.user,
        public_id=public_id,
    )
    ready = bool(
        export.expires_at
        and export.expires_at > timezone.now()
        and export.payload is not None
    )
    form = PasswordForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and ready and _reauthenticate(request, form):
        response = JsonResponse(downloadable_payload(export))
        response.headers["Content-Disposition"] = (
            'attachment; filename="lokam-export-v1.json"'
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response
    if export.expires_at and not ready and export.payload is not None:
        ExportJob.objects.filter(pk=export.pk, expires_at__lte=timezone.now()).update(
            payload=None
        )
    return _export_page(request, {"form": form, "export": export, "ready": ready})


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
