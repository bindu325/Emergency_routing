"""
Intelligence app URL configuration.
"""
from django.urls import path

from . import views

app_name = "intelligence"

urlpatterns = [
    path("models/", views.RLModelListView.as_view(), name="model-list"),
    path("training/", views.TrainingRunListCreateView.as_view(), name="training-list"),
    path("genai/", views.genai_analyze, name="genai-analyze"),
    path("genai/decide-route/", views.genai_decide_route, name="genai-decide-route"),
    path("pipeline/feedback/", views.pipeline_feedback, name="pipeline-feedback"),
    path("pipeline/reroute/", views.pipeline_reroute, name="pipeline-reroute"),
    path("pipeline/train-rl/", views.pipeline_train_rl, name="pipeline-train-rl"),
    path("pipeline/telemetry/", views.pipeline_telemetry, name="pipeline-telemetry"),
    path("pipeline/trace/<int:emergency_id>/", views.emergency_pipeline_trace, name="pipeline-trace"),
]
