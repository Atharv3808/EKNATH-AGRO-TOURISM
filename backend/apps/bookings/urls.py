from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BookingViewSet,
    ResourceAvailabilityView,
    ResourceBlockViewSet,
    ResourceMaintenanceView,
)

router = DefaultRouter()
router.register("bookings", BookingViewSet, basename="booking")
router.register("resource-blocks", ResourceBlockViewSet, basename="resource-block")

urlpatterns = [
    path("resources/availability/", ResourceAvailabilityView.as_view(), name="resource-availability"),
    path("resources/<int:pk>/maintenance/", ResourceMaintenanceView.as_view(), name="resource-maintenance"),
    path("", include(router.urls)),
]
