from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ExpenseViewSet, VendorPaymentViewSet

router = DefaultRouter()
router.register("expenses", ExpenseViewSet, basename="expense")
router.register("vendor-payments", VendorPaymentViewSet, basename="vendor-payment")

urlpatterns = [
    path("", include(router.urls)),
]
