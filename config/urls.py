"""
URL configuration for the Intelligent Emergency Vehicle Routing System.
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    # Django Admin
    path("admin/", admin.site.urls),

    # API Routes
    path("api/emergency/", include("apps.emergency.urls")),
    path("api/routing/", include("apps.routing.urls")),
    path("api/hospitals/", include("apps.hospitals.urls")),
    path("api/simulation/", include("apps.simulation.urls")),
    path("api/intelligence/", include("apps.intelligence.urls")),
    
    # Frontend Dashboard (Root)
    path("", include("apps.dashboard.urls")),
]
