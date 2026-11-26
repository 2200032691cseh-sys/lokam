from django.urls import path

from .views import connections

app_name = "social"
urlpatterns = [path("", connections, name="connections")]
