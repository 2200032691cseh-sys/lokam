from django.urls import path

from . import views

app_name = "discovery"
urlpatterns = [
    path("", views.discover, name="discover"),
    path("interests/", views.interests, name="interests"),
    path("feedback/", views.feedback, name="feedback"),
    path("reset/", views.reset, name="reset"),
]
