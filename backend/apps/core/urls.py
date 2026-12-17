from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AuditLogViewSet,
    BusinessProfileViewSet,
    BusinessSettingsViewSet,
    FinancialYearViewSet,
    HealthCheckView,
)

router = DefaultRouter()
router.register("business-profiles", BusinessProfileViewSet, basename="business-profile")
router.register("business-settings", BusinessSettingsViewSet, basename="business-settings")
router.register("financial-years", FinancialYearViewSet, basename="financial-year")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("", include(router.urls)),
]
