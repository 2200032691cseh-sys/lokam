from django.urls import path

from . import views

app_name = "timeline"
urlpatterns = [
    path("", views.index, name="index"),
    path("new/", views.edit_chapter, name="chapter-new"),
    path("<uuid:chapter_id>/", views.edit_chapter, name="chapter-edit"),
    path("<uuid:chapter_id>/add/", views.edit_item, name="item-add"),
    path("<uuid:chapter_id>/items/<uuid:item_id>/", views.edit_item, name="item-edit"),
    path(
        "view/<str:username>/<uuid:chapter_id>/", views.chapter_detail, name="chapter"
    ),
]
