from decimal import Decimal
from django.db.models import F, Sum
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAccountantOrAbove
from apps.core.audit import log_audit_event

from .models import Vendor
from .serializers import VendorSerializer


class VendorViewSet(viewsets.ModelViewSet):
    """CRUD APIs for vendors with GSTIN/contact validation, search, and filtering."""

    serializer_class = VendorSerializer
    permission_classes = [IsAccountantOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["category", "state_code", "is_active"]
    search_fields = ["name", "contact_person", "mobile", "email", "gstin", "category"]
    ordering_fields = ["id", "name", "created_at"]

    def get_queryset(self):
        return Vendor.objects.filter(deleted_at__isnull=True)

    def perform_create(self, serializer):
        vendor = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="Vendor",
            object_id=vendor.id,
            object_repr=str(vendor),
            request=self.request,
        )

    def perform_update(self, serializer):
        vendor = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="Vendor",
            object_id=vendor.id,
            object_repr=str(vendor),
            request=self.request,
        )

    def perform_destroy(self, instance):
        instance.soft_delete()
        log_audit_event(
            user=self.request.user,
            action="DELETE",
            model_name="Vendor",
            object_id=instance.id,
            object_repr=str(instance),
            request=self.request,
        )

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    @action(detail=True, methods=["get"], url_path="ledger")
    def ledger(self, request, pk=None):
        from apps.expenses.models import Expense, VendorPayment

        vendor = self.get_object()
        expenses = Expense.objects.filter(vendor=vendor, deleted_at__isnull=True)
        payments = VendorPayment.objects.filter(vendor=vendor)

        total_billed = expenses.aggregate(total=Sum(F("amount") + F("gst_amount")))["total"] or Decimal("0.00")
        total_paid = payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

        return Response(
            {
                "vendor_id": vendor.id,
                "vendor_name": vendor.name,
                "total_billed": str(total_billed),
                "total_paid": str(total_paid),
                "outstanding_payable": str(Decimal(total_billed) - Decimal(total_paid)),
                "expenses": [
                    {
                        "id": e.id,
                        "expense_reference": e.expense_reference,
                        "expense_date": str(e.expense_date),
                        "description": e.description,
                        "total_amount": str(e.total_amount),
                    }
                    for e in expenses
                ],
                "payments": [
                    {
                        "id": p.id,
                        "payment_reference": p.payment_reference,
                        "payment_date": str(p.payment_date),
                        "payment_method": p.payment_method,
                        "amount": str(p.amount),
                    }
                    for p in payments
                ],
            }
        )
