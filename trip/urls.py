"""Public application routes."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.index),
    path("api/health/", views.health),
    path("api/csrf/", views.csrf),
    path("api/places/", views.places),
    path("api/heat/<uuid:heat_id>/", views.corridor_weather),
    path("api/plan/", views.plan),
]
