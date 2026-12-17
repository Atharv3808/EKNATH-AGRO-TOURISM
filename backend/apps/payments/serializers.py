from decimal import Decimal
from django.db import IntegrityError, transaction
from rest_framework import serializers

from apps.accounts.models import RoleCode

from .models import Payment, PaymentAllocation, PaymentType
from .services import apply_payment_allocations, generate_payment_reference


class PaymentAllocationSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)

    class Meta:
        model = PaymentAllocation
        fields = ["id", "invoice", "invoice_number", "allocated_amount", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_allocated_amount(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Allocated amount must be greater than zero.")
        return value


class PaymentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    allocations = PaymentAllocationSerializer(many=True, required=False)

    class Meta:
        model = Payment
        fields = [
            "id",
            "payment_reference",
            "customer",
            "customer_name",
            "booking",
            "payment_type",
            "payment_method",
            "amount",
            "transaction_id",
            "payment_date",
            "notes",
            "is_reconciled",
            "allocations",
            "created_at",
        ]
        read_only_fields = ["id", "payment_reference", "created_at"]
        extra_kwargs = {
            "transaction_id": {"required": False, "allow_blank": True, "default": ""},
            "payment_date": {"required": False},
        }

    def validate_amount(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Payment amount must be greater than zero.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        allocations_data = validated_data.pop("allocations", [])
        request = self.context.get("request")
        actor = request.user if request else None

        if validated_data.get("payment_type") == PaymentType.REFUND and actor:
            if not actor.has_role(
                RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER, RoleCode.ACCOUNTANT
            ):
                raise serializers.ValidationError(
                    {"payment_type": "Only Manager, Accountant, or Admin can record refunds."}
                )

        validated_data["payment_reference"] = generate_payment_reference()
        validated_data["recorded_by"] = actor

        try:
            payment = Payment.objects.create(**validated_data)
        except IntegrityError:
            raise serializers.ValidationError(
                {"transaction_id": "Duplicate transaction_id for this payment method."}
            )

        if allocations_data:
            apply_payment_allocations(payment, allocations_data)
        return payment
