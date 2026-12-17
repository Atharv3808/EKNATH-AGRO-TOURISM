from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    GSTCalculateBatchView,
    GSTCalculatePreviewView,
    GSTConfigurationViewSet,
    GSTRuleVersionViewSet,
    GSTServiceCategoryViewSet,
)

router = DefaultRouter()
router.register("gst/categories", GSTServiceCategoryViewSet, basename="gst-category")
router.register("gst/configurations", GSTConfigurationViewSet, basename="gst-configuration")
router.register("gst/rule-versions", GSTRuleVersionViewSet, basename="gst-rule-version")

urlpatterns = [
    path("gst/calculate/", GSTCalculateBatchView.as_view(), name="gst-calculate"),
    path("gst/calculate-preview/", GSTCalculatePreviewView.as_view(), name="gst-calculate-preview"),
    path("", include(router.urls)),
]
