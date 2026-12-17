from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    InvoiceTemplateAssetView,
    InvoiceTemplateConfigView,
    InvoiceTemplateResetView,
    InvoiceViewSet,
)

router = DefaultRouter()
router.register("invoices", InvoiceViewSet, basename="invoice")

urlpatterns = [
    path("invoice-template/", InvoiceTemplateConfigView.as_view(), name="invoice-template"),
    path("invoice-template/asset/", InvoiceTemplateAssetView.as_view(), name="invoice-template-asset"),
    path("invoice-template/reset/", InvoiceTemplateResetView.as_view(), name="invoice-template-reset"),
    path("", include(router.urls)),
]
