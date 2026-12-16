from datetime import timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.collections.services import visible_collections
from apps.profiles.models import PageKey
from apps.profiles.services import visible_pages, visible_profiles

from .models import Report


class ReportForm(forms.Form):
    category = forms.ChoiceField(choices=Report.Category.choices)
    evidence = forms.CharField(
        max_length=1000, required=False, widget=forms.Textarea(attrs={"rows": 4})
    )


def _report_target(user, username, collection_id):
    if collection_id is not None:
        collection = get_object_or_404(
            visible_collections(user).exclude(owner=user), public_id=collection_id
        )
        return collection.title, {"collection": collection}
    profile = get_object_or_404(
        visible_profiles(user).exclude(user=user), user__username=username
    )
    if not visible_pages(profile, user).filter(key=PageKey.HOME).exists():
        raise Http404
    return profile.user.username, {"target_user": profile.user}


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def report(request, username=None, collection_id=None):
    user = request.user
    label, target = _report_target(user, username, collection_id)
    form = ReportForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=user.pk)
            _, target = _report_target(user, username, collection_id)
            recent = Report.objects.filter(
                reporter=user, created_at__gte=timezone.now() - timedelta(days=1)
            )
            values = {**target, **form.cleaned_data}
            if recent.filter(**values).exists():
                messages.success(request, "Report received.")
                return redirect("social:connections")
            if recent.count() >= 5:
                form.add_error(None, "You can submit up to five reports in 24 hours.")
            else:
                Report.objects.create(reporter=user, **values)
                messages.success(request, "Report received.")
                return redirect("social:connections")
    response = render(request, "profiles/report.html", {"form": form, "target": label})
    response.headers["Referrer-Policy"] = "same-origin"
    return response
