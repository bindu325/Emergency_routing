from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.DashboardIndexView.as_view(), name="index"),
    path("dispatch", views.DispatchView.as_view(), name="dispatch"),
    path("traffic-control", views.TrafficControlView.as_view(), name="traffic-control"),
    path("hospitals", views.HospitalsView.as_view(), name="hospitals"),
    path("outcomes", views.OutcomesView.as_view(), name="outcomes"),
]
