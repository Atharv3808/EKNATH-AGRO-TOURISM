from django.urls import path

from .views import (
    CalendarReportView,
    DashboardSummaryView,
    FinancialReportView,
    GSTReportView,
    OperationalReportView,
    ReportExportView,
)

urlpatterns = [
    path("dashboard/summary/", DashboardSummaryView.as_view(), name="dashboard-summary"),
    path("reports/calendar/", CalendarReportView.as_view(), name="report-calendar"),
    path("reports/financial/", FinancialReportView.as_view(), name="report-financial"),
    path("reports/gst/", GSTReportView.as_view(), name="report-gst"),
    path("reports/operational/", OperationalReportView.as_view(), name="report-operational"),
    path("reports/export/", ReportExportView.as_view(), name="report-export"),
]
