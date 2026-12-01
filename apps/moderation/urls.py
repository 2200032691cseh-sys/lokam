from django.urls import path

from . import staff

app_name = "moderation"
urlpatterns = [
    path("", staff.queue, name="queue"),
    path("verify/", staff.verify, name="verify"),
    path("case/<int:report_id>/", staff.case, name="case"),
    path("appeals/", staff.appeals, name="appeals"),
]
