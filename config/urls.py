"""Platform route declarations."""

from django.urls import include, path
from django.views.generic import TemplateView

from apps.operations.health import live, ready

from .policy_pages import policy_review

urlpatterns = [
    path("health/live/", live, name="health-live"),
    path("health/ready/", ready, name="health-ready"),
    path("", include("apps.profiles.urls")),
    path("connections/", include("apps.social.urls")),
    path("moderation/", include("apps.moderation.urls")),
    path("data/", include("apps.portability.urls")),
    path("policy-review/<slug:page>/", policy_review, name="policy-review"),
    path("account/", include("apps.accounts.urls")),
    path("catalogue/", include("apps.catalogue.urls")),
    path("saved/", include("apps.libraries.urls")),
    path("collections/", include("apps.collections.urls")),
    path("memories/", include("apps.memories.urls")),
    path("timeline/", include("apps.timeline.urls")),
    path("discover/", include("apps.discovery.urls")),
    path("search/", include("apps.search.urls")),
    path("images/", include("apps.media.urls")),
    path(
        "", TemplateView.as_view(template_name="platform/landing.html"), name="landing"
    ),
]
