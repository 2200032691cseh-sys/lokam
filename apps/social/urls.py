from django.urls import path

from apps.moderation.views import report

from .views import connections, notifications

app_name = "social"
urlpatterns = [
    path("", connections, name="connections"),
    path("notifications/", notifications, name="notifications"),
    path("report/profile/<str:username>/", report, name="report-profile"),
    path("report/collection/<uuid:collection_id>/", report, name="report-collection"),
]
