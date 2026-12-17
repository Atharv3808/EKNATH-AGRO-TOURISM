from decimal import Decimal
from django.db.models import F, Sum
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import RoleCode
from apps.accounts.permissions import IsAccountantOrAbove
from apps.core.audit import log_audit_event

from .models import Expense, ExpenseAttachment, VendorPayment
from .serializers import ExpenseAttachmentSerializer, ExpenseSerializer, VendorPaymentSerializer


class ExpenseViewSet(viewsets.ModelViewSet):
    """
    Manage business expenses, receipt attachments, and ITC eligibility tracking.
    Deletion is restricted to Admin/SuperAdmin.
    """

    serializer_class = ExpenseSerializer
    permission_classes = [IsAccountantOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["category", "vendor", "is_itc_eligible", "payment_method"]
    search_fields = ["expense_reference", "description", "reference_number", "vendor__name"]
    ordering_fields = ["expense_date", "amount", "id"]

    def get_queryset(self):
        return Expense.objects.filter(deleted_at__isnull=True).select_related("vendor").prefetch_related("attachments")

    def perform_create(self, serializer):
        expense = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="Expense",
            object_id=expense.id,
            object_repr=str(expense),
            request=self.request,
        )

    def perform_destroy(self, instance):
        if not self.request.user.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN):
            raise PermissionDenied("Only Administrator or Super Admin can delete expenses.")
        instance.deleted_at = timezone.now()
        instance.save(update_fields=["deleted_at", "updated_at"])
        log_audit_event(
            user=self.request.user,
            action="DELETE",
            model_name="Expense",
            object_id=instance.id,
            object_repr=str(instance),
            request=self.request,
        )

    @extend_schema(request=ExpenseAttachmentSerializer, responses=ExpenseAttachmentSerializer)
    @action(
        detail=True,
        methods=["post"],
        url_path="attachments",
        parser_classes=[MultiPartParser, FormParser],
    )
    def upload_attachment(self, request, pk=None):
        expense = self.get_object()
        file_obj = request.FILES.get("file")
        serializer = ExpenseAttachmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        att = serializer.save(
            expense=expense,
            original_filename=file_obj.name if file_obj else "",
            uploaded_by=request.user,
        )
        return Response(ExpenseAttachmentSerializer(att).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        qs = self.get_queryset()
        totals = qs.aggregate(
            total_base=Sum("amount"),
            total_gst=Sum("gst_amount"),
        )
        itc_total = qs.filter(is_itc_eligible=True).aggregate(total=Sum("gst_amount"))["total"] or Decimal("0.00")
        by_category = list(
            qs.values("category")
            .annotate(total_amount=Sum(F("amount") + F("gst_amount")))
            .order_by("-total_amount")
        )
        return Response(
            {
                "total_base_amount": str(totals["total_base"] or Decimal("0.00")),
                "total_gst_amount": str(totals["total_gst"] or Decimal("0.00")),
                "eligible_itc_amount": str(itc_total),
                "by_category": [
                    {"category": r["category"], "total_amount": str(r["total_amount"])}
                    for r in by_category
                ],
            }
        )


class VendorPaymentViewSet(viewsets.ModelViewSet):
    """Record and track payments made to vendors."""

    queryset = VendorPayment.objects.select_related("vendor", "expense").all()
    serializer_class = VendorPaymentSerializer
    permission_classes = [IsAccountantOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["vendor", "payment_method"]
    search_fields = ["payment_reference", "transaction_reference", "vendor__name"]
    ordering_fields = ["payment_date", "amount", "id"]
