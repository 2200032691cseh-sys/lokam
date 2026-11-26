from django.urls import path

from . import views

app_name = "collections"
urlpatterns = [
    path("travel/", views.travel, name="travel"),
    path("travel/new/", views.edit_travel, name="travel-new"),
    path("travel/<uuid:collection_id>/", views.edit_travel, name="travel-edit"),
]
