from django.urls import path

from .views import DashboardView, ReportView, ShipmentsExportView

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="analytics-dashboard"),
    path("report/", ReportView.as_view(), name="analytics-report"),
    path("shipments.csv", ShipmentsExportView.as_view(), name="analytics-export"),
]
