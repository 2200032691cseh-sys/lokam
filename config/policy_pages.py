from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

PAGES = {
    "help": "Help",
    "about": "About Lokam",
    "privacy": "Privacy",
    "terms": "Terms of use",
    "community": "Community guidelines",
    "credits": "Copyright and credits",
}


@never_cache
@require_safe
def policy_review(request, page):
    if not request.user.is_staff or page not in PAGES:
        raise Http404
    return render(
        request,
        f"platform/policies/{page}.html",
        {"title": PAGES[page], "policy_pages": PAGES},
    )
