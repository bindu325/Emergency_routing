from django.views.generic import TemplateView


class DashboardIndexView(TemplateView):
    template_name = "dashboard/index.html"


class DispatchView(TemplateView):
    template_name = "dashboard/dispatch.html"


class TrafficControlView(TemplateView):
    template_name = "dashboard/traffic_control.html"


class HospitalsView(TemplateView):
    template_name = "dashboard/hospitals.html"


class OutcomesView(TemplateView):
    template_name = "dashboard/outcomes.html"
