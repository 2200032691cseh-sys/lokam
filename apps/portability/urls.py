from django.urls import path

from . import views

app_name = "portability"
urlpatterns = [
    path("import/", views.upload, name="import"),
    path("export/", views.exports, name="export"),
    path("export/<uuid:public_id>/", views.export_detail, name="export-detail"),
    path("erase/", views.erase_account, name="erase"),
    path("erase/received/", views.erasure_received, name="erasure-received"),
    path("import/<uuid:public_id>/", views.import_detail, name="import-detail"),
]
