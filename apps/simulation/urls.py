"""
Simulation app URL configuration.
"""
from django.urls import path

from . import views

app_name = "simulation"

urlpatterns = [
    path("", views.SimulationListView.as_view(), name="list-create"),
    path("start/", views.start_simulation, name="start_default"),
    path("stop/", views.stop_simulation, name="stop_default"),
    path("<int:pk>/start/", views.start_simulation, name="start"),
    path("<int:pk>/stop/", views.stop_simulation, name="stop"),
    path("<int:pk>/status/", views.simulation_status, name="status"),
    path("dispatch/", views.dispatch_ambulance, name="dispatch"),
    path("locations/", views.location_profiles_list, name="locations"),
    path("locations/<str:profile_id>/", views.location_profile_detail, name="location-detail"),
]
