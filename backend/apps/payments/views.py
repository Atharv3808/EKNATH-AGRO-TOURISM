from decimal import Decimal
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsStaffOrAbove
from apps.core.audit import log_audit_event

from .models import Payment, PaymentType
from .pdf import generate_payment_receipt_pdf_bytes
from .serializers import PaymentSerializer


class PaymentViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """
    Record customer payments & refunds, allocate across invoices, generate receipts,
    and view daily collections. Payments are immutable once recorded.
    """

    queryset = (
        Payment.objects.select_related("customer", "booking", "recorded_by")
        .prefetch_related("allocations__invoice")
        .all()
    )
    serializer_class = PaymentSerializer
    permission_classes = [IsStaffOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["customer", "booking", "payment_type", "payment_method", "is_reconciled"]
    search_fields = ["payment_reference", "transaction_id", "customer__name", "customer__mobile"]
    ordering_fields = ["payment_date", "amount", "id"]

    def perform_create(self, serializer):
        payment = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="Payment",
            object_id=payment.id,
            object_repr=str(payment),
            changes={"amount": str(payment.amount), "method": payment.payment_method},
            request=self.request,
        )

    @extend_schema(responses={200: OpenApiTypes.BINARY})
    @action(detail=True, methods=["get"], url_path="receipt-pdf")
    def receipt_pdf(self, request, pk=None):
        payment = self.get_object()
        pdf_bytes = generate_payment_receipt_pdf_bytes(payment)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{payment.payment_reference}.pdf"'
        return response

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    @action(detail=False, methods=["get"], url_path="daily-collections")
    def daily_collections(self, request):
        date_str = request.query_params.get("date")
        target_date = parse_date(date_str) if date_str else timezone.localdate()
        if not target_date:
            target_date = timezone.localdate()

        qs = Payment.objects.filter(payment_date__date=target_date)
        collections = qs.exclude(payment_type=PaymentType.REFUND)
        refunds = qs.filter(payment_type=PaymentType.REFUND)

        by_method = list(
            collections.values("payment_method").annotate(total=Sum("amount")).order_by("payment_method")
        )
        total_collected = collections.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        total_refunded = refunds.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

        return Response(
            {
                "date": str(target_date),
                "total_collected": str(total_collected),
                "total_refunded": str(total_refunded),
                "net_collections": str(total_collected - total_refunded),
                "by_method": [
                    {"payment_method": row["payment_method"], "total": str(row["total"])}
                    for row in by_method
                ],
            }
        )
