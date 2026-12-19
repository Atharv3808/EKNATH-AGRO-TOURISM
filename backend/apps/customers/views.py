from decimal import Decimal
from django.db.models import Sum
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsStaffOrAbove
from apps.core.audit import log_audit_event

from .models import Customer
from .serializers import CustomerSerializer


class CustomerViewSet(viewsets.ModelViewSet):
    """CRUD APIs for customers with GSTIN/contact validation, search, and filtering."""

    serializer_class = CustomerSerializer
    permission_classes = [IsStaffOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["customer_type", "state_code", "is_active"]
    search_fields = ["name", "mobile", "alternate_mobile", "email", "gstin", "city"]
    ordering_fields = ["id", "name", "created_at"]

    @action(detail=False, methods=["get"], url_path="check-duplicate")
    def check_duplicate(self, request):
        mobile = (request.query_params.get("mobile") or "").strip()
        if not mobile:
            return Response({"duplicates": []})
        qs = self.get_queryset().filter(mobile=mobile)
        exclude_id = request.query_params.get("exclude_id")
        if exclude_id and exclude_id.isdigit():
            qs = qs.exclude(pk=int(exclude_id))
        return Response({"duplicates": CustomerSerializer(qs[:5], many=True).data})

    def get_queryset(self):
        return Customer.objects.filter(deleted_at__isnull=True)

    def perform_create(self, serializer):
        customer = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="Customer",
            object_id=customer.id,
            object_repr=str(customer),
            request=self.request,
        )

    def perform_update(self, serializer):
        customer = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="Customer",
            object_id=customer.id,
            object_repr=str(customer),
            request=self.request,
        )

    def perform_destroy(self, instance):
        instance.soft_delete()
        log_audit_event(
            user=self.request.user,
            action="DELETE",
            model_name="Customer",
            object_id=instance.id,
            object_repr=str(instance),
            request=self.request,
        )

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    @action(detail=True, methods=["get"], url_path="ledger")
    def ledger(self, request, pk=None):
        from apps.billing.models import Invoice, InvoiceStatus
        from apps.payments.models import Payment, PaymentType

        customer = self.get_object()
        invoices = Invoice.objects.filter(
            customer=customer, deleted_at__isnull=True
        ).exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
        payments = Payment.objects.filter(customer=customer)

        total_invoiced = invoices.aggregate(total=Sum("grand_total"))["total"] or Decimal("0.00")
        total_paid = payments.exclude(payment_type=PaymentType.REFUND).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        total_refunded = payments.filter(payment_type=PaymentType.REFUND).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        net_paid = Decimal(total_paid) - Decimal(total_refunded)

        return Response(
            {
                "customer_id": customer.id,
                "customer_name": customer.name,
                "total_invoiced": str(total_invoiced),
                "total_paid": str(net_paid),
                "outstanding_balance": str(Decimal(total_invoiced) - net_paid),
                "invoices": [
                    {
                        "id": inv.id,
                        "invoice_number": inv.invoice_number,
                        "invoice_date": str(inv.invoice_date),
                        "grand_total": str(inv.grand_total),
                        "balance_due": str(inv.balance_due),
                        "status": inv.status,
                    }
                    for inv in invoices
                ],
                "payments": [
                    {
                        "id": p.id,
                        "payment_reference": p.payment_reference,
                        "payment_date": p.payment_date.isoformat(),
                        "payment_type": p.payment_type,
                        "payment_method": p.payment_method,
                        "amount": str(p.amount),
                    }
                    for p in payments
                ],
            }
        )
