from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AnonymousUser
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from apps.catalogue.models import ItemKind
from apps.collections.services import visible_bucket_list, visible_collections
from apps.core.policies import Visibility, viewer_owns
from apps.discovery.statistics import interest_statistics
from apps.libraries.forms import FavouritesFilterForm, LibraryFilterForm
from apps.libraries.services import (
    PAGE_KINDS,
    favourites,
    filter_saved_items,
    page_items,
)
from apps.media.views import image_response
from apps.memories.services import visible_memories
from apps.social.interests import shared_interests
from apps.timeline.services import visible_chapters

from .forms import PageForm, ProfileForm
from .home import home_favourites, home_features, visible_avatar
from .models import PageKey
from .services import (
    create_profile,
    move_page,
    update_page,
    visible_pages,
    visible_profiles,
)

FILTERABLE_PAGES = {
    PageKey.BOOKS: ItemKind.BOOK,
    PageKey.MOVIES: ItemKind.MOVIE,
    PageKey.TV: ItemKind.SHOW,
    PageKey.MUSIC: ItemKind.MUSIC_RECORDING,
    PageKey.HISTORY: ItemKind.HISTORY,
    PageKey.CULTURE: ItemKind.CULTURE,
    PageKey.TRAVEL: ItemKind.PLACE,
    PageKey.FOOD: ItemKind.DISH,
    PageKey.LANGUAGES: ItemKind.LANGUAGE,
    PageKey.MYTHOLOGY: ItemKind.MYTHOLOGY,
    PageKey.PHILOSOPHY: ItemKind.CONCEPT,
    PageKey.ACTIVITIES: ItemKind.ACTIVITY,
    PageKey.LEARNING: ItemKind.LEARNING,
}


@never_cache
@require_safe
def website(request, username, page=PageKey.HOME):
    if page == PageKey.HOME and request.resolver_match.url_name == "page":
        raise Http404
    viewer = request.user
    preview = request.GET.get("preview") == "public" and (
        viewer.is_authenticated and viewer.username == username
    )
    if preview:
        viewer = AnonymousUser()
    profile = get_object_or_404(
        visible_profiles(viewer).select_related("avatar"), user__username=username
    )
    current = get_object_or_404(
        visible_pages(profile, viewer, include_disabled_for_owner=True), key=page
    )
    item_page = None
    library_filter = None
    memory_page = None
    collection_page = None
    bucket_page = None
    statistics = None
    timeline_page = None
    if current.key in PAGE_KINDS:
        rows = page_items(profile, viewer, current)
        if kind := FILTERABLE_PAGES.get(current.key):
            library_filter = LibraryFilterForm(request.GET or None, kind=kind)
            if library_filter.is_valid():
                rows = filter_saved_items(rows, **library_filter.cleaned_data)
        item_page = Paginator(rows, 24).get_page(request.GET.get("page"))
    if current.key == PageKey.MEMORIES:
        memory_page = Paginator(visible_memories(profile, viewer), 24).get_page(
            request.GET.get("page")
        )
    if current.key == PageKey.COLLECTIONS:
        collection_page = Paginator(
            visible_collections(viewer).filter(owner_id=profile.user_id), 24
        ).get_page(request.GET.get("page"))
    if current.key == PageKey.FAVOURITES:
        rows = favourites(profile, viewer)
        ordering = ("item__title_key", "pk")
        library_filter = FavouritesFilterForm(request.GET or None)
        if library_filter.is_valid():
            data = library_filter.cleaned_data
            if data["kind"]:
                rows = rows.filter(item__kind=data["kind"])
            if data["query"]:
                rows = rows.filter(
                    Q(item__title_key__contains=data["query"])
                    | Q(item__aliases__title_key__contains=data["query"])
                ).distinct()
            if data["featured"]:
                rows = rows.filter(pk__in=home_favourites(profile, viewer).values("pk"))
            if data["order"] == "type":
                ordering = ("item__kind", *ordering)
        item_page = Paginator(rows.order_by(*ordering), 24).get_page(
            request.GET.get("page")
        )
    if current.key == PageKey.BUCKET_LIST:
        bucket_page = Paginator(visible_bucket_list(profile, viewer), 24).get_page(
            request.GET.get("page")
        )
    if current.key == PageKey.STATISTICS:
        statistics = interest_statistics(profile, viewer)
    if current.key == PageKey.TIMELINE:
        timeline_page = Paginator(visible_chapters(profile, viewer), 24).get_page(
            request.GET.get("page")
        )
    return render(
        request,
        "profiles/site.html",
        {
            "profile": profile,
            "page": current,
            "pages": visible_pages(profile, viewer),
            "owner": viewer_owns(viewer, profile.user_id),
            "preview": preview,
            "public_link": request.build_absolute_uri(request.path)
            if current.enabled
            and not profile.moderation_hidden
            and profile.visibility == Visibility.PUBLIC
            and current.visibility == Visibility.PUBLIC
            else "",
            "item_page": item_page,
            "library_filter": library_filter,
            "memory_page": memory_page,
            "collection_page": collection_page,
            "bucket_page": bucket_page,
            "statistics": statistics,
            "timeline_page": timeline_page,
            "shared_interests": shared_interests(profile, viewer)
            if current.key == PageKey.HOME
            else (),
            **(home_features(profile, viewer) if current.key == PageKey.HOME else {}),
        },
    )


@never_cache
@require_safe
def avatar(request, username):
    profile = get_object_or_404(
        visible_profiles(request.user).select_related("avatar"), user__username=username
    )
    get_object_or_404(
        visible_pages(profile, request.user, include_disabled_for_owner=True),
        key=PageKey.HOME,
    )
    asset = visible_avatar(profile, request.user)
    if asset is None:
        raise Http404
    return image_response(asset, "small")


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def configure(request):
    profile = create_profile(request.user)
    form = ProfileForm(
        request.POST if request.method == "POST" else None, instance=profile
    )
    if form.is_valid():
        form.save()
        messages.success(request, "Profile settings saved.")
        return redirect("profiles:settings")
    response = render(
        request,
        "profiles/settings.html",
        {
            "profile": profile,
            "form": form,
            "visibility_options": PageForm.base_fields["visibility"].choices,
        },
    )
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@never_cache
@login_required
@require_POST
def configure_page(request, key):
    if key not in PageKey.values:
        raise Http404
    action = request.POST.get("action")
    if action in {"up", "down"}:
        move_page(request.user, key, -1 if action == "up" else 1)
    else:
        form = PageForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Choose a valid page visibility.")
            return redirect("profiles:settings")
        update_page(request.user, key, **form.cleaned_data)
    messages.success(request, "Page settings saved.")
    return redirect("profiles:settings")
