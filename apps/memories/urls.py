from django.urls import path

from . import views

app_name = "memories"
urlpatterns = [
    path("", views.workspace, name="workspace"),
    path("albums/new/", views.edit_record, {"mode": "album"}, name="album-new"),
    path(
        "albums/<uuid:public_id>/",
        views.edit_record,
        {"mode": "album"},
        name="album-edit",
    ),
    path(
        "albums/<uuid:public_id>/add-photo/",
        views.edit_photo,
        {"mode": "album"},
        name="album-photo-add",
    ),
    path(
        "albums/<uuid:public_id>/photos/<uuid:photo_id>/",
        views.edit_photo,
        {"mode": "album"},
        name="album-photo-edit",
    ),
    path("new/", views.edit_record, {"mode": "memory"}, name="memory-new"),
    path(
        "<uuid:public_id>/", views.edit_record, {"mode": "memory"}, name="memory-edit"
    ),
    path(
        "<uuid:public_id>/add-photo/",
        views.edit_photo,
        {"mode": "memory"},
        name="memory-photo-add",
    ),
    path(
        "<uuid:public_id>/photos/<uuid:photo_id>/",
        views.edit_photo,
        {"mode": "memory"},
        name="memory-photo-edit",
    ),
    path("view/<str:username>/<uuid:memory_id>/", views.detail, name="detail"),
    path(
        "view/<str:username>/<uuid:memory_id>/<uuid:photo_id>/<slug:variant>/",
        views.public_photo,
        name="public-photo",
    ),
]
