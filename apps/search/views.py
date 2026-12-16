from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Count, Window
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
        rows = search_rows(request.user, **data)
        page_number = request.GET.get("page")
        if scope == "catalogue" and page_number in (None, "1"):
            # Get the first page and its exact total in one database round trip.
            first_page = list(rows.annotate(search_total=Window(Count("pk")))[:24])
            paginator = Paginator(first_page, 24)
            paginator.count = first_page[0].search_total if first_page else 0
            page_obj = paginator.page(1)
        else:
            page_obj = Paginator(rows, 24).get_page(page_number)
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
