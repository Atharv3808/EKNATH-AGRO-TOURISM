from rest_framework import serializers

from apps.core.validators import validate_gstin_state_consistency

from .models import Vendor


class VendorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vendor
        fields = [
            "id",
            "name",
            "contact_person",
            "mobile",
            "email",
            "address",
            "city",
            "state",
            "state_code",
            "gstin",
            "category",
            "notes",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_gstin(self, value: str) -> str:
        return value.strip().upper() if value else ""

    def validate(self, attrs):
        gstin = attrs.get("gstin", getattr(self.instance, "gstin", ""))
        state_code = attrs.get("state_code", getattr(self.instance, "state_code", ""))
        validate_gstin_state_consistency(gstin, state_code)
        return attrs
