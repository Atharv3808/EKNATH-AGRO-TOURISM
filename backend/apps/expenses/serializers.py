from decimal import Decimal
from django.utils import timezone
from rest_framework import serializers

from .models import Expense, ExpenseAttachment, VendorPayment


def _next_ref(model_cls, field_name: str, prefix: str) -> str:
    now = timezone.localdate()
    full_prefix = f"{prefix}-{now.strftime('%Y%m')}-"
    last = (
        model_cls.objects.filter(**{f"{field_name}__startswith": full_prefix})
        .order_by(f"-{field_name}")
        .values_list(field_name, flat=True)
        .first()
    )
    seq = 1
    if last:
        try:
            seq = int(last.split("-")[-1]) + 1
        except ValueError:
            seq = model_cls.objects.count() + 1
    return f"{full_prefix}{seq:04d}"


class ExpenseAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseAttachment
        fields = ["id", "expense", "file", "original_filename", "uploaded_at"]
        read_only_fields = ["id", "expense", "uploaded_at"]


class ExpenseSerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source="vendor.name", read_only=True, default=None)
    total_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    attachments = ExpenseAttachmentSerializer(many=True, read_only=True)

    class Meta:
        model = Expense
        fields = [
            "id",
            "expense_reference",
            "expense_date",
            "category",
            "vendor",
            "vendor_name",
            "description",
            "amount",
            "gst_amount",
            "total_amount",
            "is_itc_eligible",
            "payment_method",
            "reference_number",
            "notes",
            "attachments",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "expense_reference", "total_amount", "created_at", "updated_at"]

    def validate_amount(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Expense amount must be greater than zero.")
        return value

    def create(self, validated_data):
        request = self.context.get("request")
        validated_data["expense_reference"] = _next_ref(Expense, "expense_reference", "EXP")
        validated_data["created_by"] = request.user if request else None
        return super().create(validated_data)


class VendorPaymentSerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source="vendor.name", read_only=True)

    class Meta:
        model = VendorPayment
        fields = [
            "id",
            "payment_reference",
            "vendor",
            "vendor_name",
            "expense",
            "amount",
            "payment_method",
            "transaction_reference",
            "payment_date",
            "notes",
            "created_at",
        ]
        read_only_fields = ["id", "payment_reference", "created_at"]

    def validate_amount(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Vendor payment amount must be greater than zero.")
        return value

    def create(self, validated_data):
        request = self.context.get("request")
        validated_data["payment_reference"] = _next_ref(VendorPayment, "payment_reference", "VPAY")
        validated_data["recorded_by"] = request.user if request else None
        return super().create(validated_data)
