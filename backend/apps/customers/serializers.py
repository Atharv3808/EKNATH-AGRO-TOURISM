from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.core.validators import validate_gstin_state_consistency

from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    allow_duplicate = serializers.BooleanField(write_only=True, required=False, default=False)

    class Meta:
        model = Customer
        fields = [
            "id",
            "name",
            "mobile",
            "alternate_mobile",
            "email",
            "address",
            "city",
            "state",
            "state_code",
            "pin_code",
            "gstin",
            "customer_type",
            "notes",
            "is_active",
            "allow_duplicate",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_gstin(self, value: str) -> str:
        return value.strip().upper() if value else ""

    def validate(self, attrs):
        allow_duplicate = attrs.pop("allow_duplicate", False)
        gstin = attrs.get("gstin", getattr(self.instance, "gstin", ""))
        state_code = attrs.get("state_code", getattr(self.instance, "state_code", ""))
        try:
            validate_gstin_state_consistency(gstin, state_code)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"gstin": exc.messages}) from exc

        mobile_provided = "mobile" in attrs
        mobile = attrs.get("mobile", getattr(self.instance, "mobile", "")).strip()
        mobile_changed = self.instance is None or (mobile_provided and mobile != (self.instance.mobile or "").strip())
        if mobile and mobile_changed and not allow_duplicate:
            dup_qs = Customer.objects.filter(deleted_at__isnull=True, mobile=mobile)
            if self.instance is not None:
                dup_qs = dup_qs.exclude(pk=self.instance.pk)
            existing = dup_qs.first()
            if existing:
                raise serializers.ValidationError(
                    {
                        "mobile": (
                            f"A customer with mobile {mobile} already exists ({existing.name}). "
                            "Select the existing customer or confirm to save a duplicate."
                        )
                    }
                )
        return attrs
