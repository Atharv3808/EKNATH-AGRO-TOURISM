from rest_framework import serializers

from .models import AuditLog, BusinessProfile, BusinessSettings, FinancialYear
from .validators import validate_gstin_state_consistency


class BusinessSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessSettings
        fields = [
            "id",
            "business_profile",
            "invoice_prefix",
            "invoice_number_padding",
            "currency",
            "currency_symbol",
            "timezone",
            "backup_enabled",
            "backup_retention_days",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]


class BusinessProfileSerializer(serializers.ModelSerializer):
    settings = BusinessSettingsSerializer(read_only=True)

    class Meta:
        model = BusinessProfile
        fields = [
            "id",
            "business_name",
            "legal_entity_name",
            "gstin",
            "address",
            "city",
            "state",
            "state_code",
            "pin_code",
            "contact_number",
            "email",
            "website",
            "bank_name",
            "bank_account_number",
            "bank_ifsc",
            "upi_id",
            "authorized_signatory",
            "terms_and_conditions",
            "is_active",
            "settings",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        gstin = attrs.get("gstin", getattr(self.instance, "gstin", ""))
        state_code = attrs.get("state_code", getattr(self.instance, "state_code", ""))
        validate_gstin_state_consistency(gstin, state_code)
        return attrs


class FinancialYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinancialYear
        fields = [
            "id",
            "code",
            "start_date",
            "end_date",
            "is_active",
            "invoice_sequence",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "is_active", "invoice_sequence", "created_at", "updated_at"]

    def validate(self, attrs):
        start_date = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end_date = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start_date and end_date:
            if end_date <= start_date:
                raise serializers.ValidationError({"end_date": "End date must be after start date."})
            if start_date.month != 4 or start_date.day != 1:
                raise serializers.ValidationError({"start_date": "Financial year must start on April 1."})
            if end_date.month != 3 or end_date.day != 31:
                raise serializers.ValidationError({"end_date": "Financial year must end on March 31."})
        return attrs


class AuditLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "user",
            "user_email",
            "action",
            "model_name",
            "object_id",
            "object_repr",
            "changes",
            "ip_address",
            "created_at",
        ]
