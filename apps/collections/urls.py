from django.urls import path

from . import bucket, views

app_name = "collections"
urlpatterns = [
    path("bucket/", bucket.aspirations, name="bucket"),
    path("bucket/new/", bucket.edit_aspiration, name="bucket-new"),
    path("bucket/<uuid:public_id>/", bucket.edit_aspiration, name="bucket-edit"),
    path("", views.index, name="index"),
    path("new/", views.edit, name="new"),
    path("<uuid:collection_id>/", views.detail, name="detail"),
    path("<uuid:collection_id>/edit/", views.edit, name="edit"),
    path("<uuid:collection_id>/cover/", views.cover, name="cover"),
    path("<uuid:collection_id>/bookmark/", views.bookmark, name="bookmark"),
    path("<uuid:collection_id>/add/", views.add_entry, name="add-entry"),
    path(
        "<uuid:collection_id>/entries/<int:entry_id>/",
        views.change_entry,
        name="change-entry",
    ),
    path("travel/", views.travel, name="travel"),
    path("travel/new/", views.edit_travel, name="travel-new"),
    path("travel/<uuid:collection_id>/", views.edit_travel, name="travel-edit"),
]
