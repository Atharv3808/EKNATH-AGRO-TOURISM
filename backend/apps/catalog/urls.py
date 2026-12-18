from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ResourceViewSet,
    ServiceCategoryImageViewSet,
    ServiceCategoryViewSet,
    ServiceLookupView,
    ServiceViewSet,
)

router = DefaultRouter()
router.register("service-categories", ServiceCategoryViewSet, basename="service-category")
router.register("service-category-images", ServiceCategoryImageViewSet, basename="service-category-image")
router.register("services", ServiceViewSet, basename="service")
router.register("resources", ResourceViewSet, basename="resource")

urlpatterns = [
    path("services/lookup/", ServiceLookupView.as_view(), name="service-lookup"),
    path("", include(router.urls)),
]
