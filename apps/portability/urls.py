from django.urls import path

from . import views

app_name = "portability"
urlpatterns = [
    path("import/", views.upload, name="import"),
    path("import/<uuid:public_id>/", views.import_detail, name="import-detail"),
]
