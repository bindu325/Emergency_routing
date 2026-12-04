"""
Emergency app URL configuration.
"""
from django.urls import path

from . import views

app_name = "emergency"

urlpatterns = [
    path("", views.EmergencyListCreateView.as_view(), name="list-create"),
    path("stats/", views.emergency_stats, name="stats"),
    path("<int:pk>/", views.EmergencyDetailView.as_view(), name="detail"),
]
