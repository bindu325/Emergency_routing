"""
Routing app URL configuration.
"""
from django.urls import path

from . import views

app_name = "routing"

urlpatterns = [
    path("hospitals/", views.HospitalListView.as_view(), name="hospital-list"),
    path("hospitals/<int:pk>/", views.HospitalDetailView.as_view(), name="hospital-detail"),
    path("routes/", views.RouteListView.as_view(), name="route-list"),
    path("signals/", views.TrafficSignalListView.as_view(), name="signal-list"),
    path("metrics/", views.MetricsListView.as_view(), name="metrics-list"),
    path("summary/", views.routing_summary, name="summary"),
    path("outcomes/", views.routing_outcomes, name="outcomes"),
]
