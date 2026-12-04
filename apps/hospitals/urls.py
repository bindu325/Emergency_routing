"""
Hospital management API URL configuration.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "hospitals"

router = DefaultRouter()
router.register("", views.HospitalViewSet, basename="hospital")

urlpatterns = [
    path("summary/", views.hospital_network_summary, name="summary"),
    path("recommend/", views.hospital_recommendations, name="recommend"),
    path("admissions/", views.HospitalAdmissionListCreateView.as_view(), name="admission-list"),
    path("admissions/<int:pk>/discharge/", views.discharge_admission_view, name="admission-discharge"),
    path("logs/", views.HospitalResourceLogListView.as_view(), name="log-list"),
    path("", include(router.urls)),
]
