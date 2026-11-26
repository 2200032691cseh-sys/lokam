from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.libraries.services import EXTERNAL_KINDS

from .forms import GlobalSearchForm
from .services import search_rows


@never_cache
@require_safe
def index(request):
    form = GlobalSearchForm(request.GET or None)
    page_obj = None
    fallback = ""
    scope = ""
    if form.is_valid():
        data = form.cleaned_data
        scope = data["scope"]
        page_obj = Paginator(search_rows(request.user, **data), 24).get_page(
            request.GET.get("page")
        )
        if (
            request.user.is_authenticated
            and scope in {"catalogue", "library"}
            and data["kind"] in EXTERNAL_KINDS
        ):
            params = urlencode(
                {"kind": data["kind"], "query": data["query"], "external": "yes"}
            )
            fallback = f"{reverse('libraries:add')}?{params}"
    return render(
        request,
        "platform/search.html",
        {
            "form": form,
            "page_obj": page_obj,
            "scope": scope,
            "fallback": fallback,
        },
    )


@never_cache
@require_safe
def suggest(request):
    form = GlobalSearchForm(request.GET)
    if not form.is_valid():
        return JsonResponse({"suggestions": []})
    data = form.cleaned_data
    if len(data["query"]) < 2:
        return JsonResponse({"suggestions": []})
    matches = search_rows(request.user, **data)[:8]
    labels = [
        row.user.username if data["scope"] == "profiles" else row.title
        for row in matches
    ]
    return JsonResponse({"suggestions": list(dict.fromkeys(labels))})
