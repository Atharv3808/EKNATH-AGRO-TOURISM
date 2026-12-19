from decimal import Decimal
from django.db.models import Max
from rest_framework import serializers

from .models import GSTConfiguration, GSTRuleVersion, PlaceOfSupplyRule, SupplyClassification


class GSTConfigurationSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="service_category.name", read_only=True, default=None)

    class Meta:
        model = GSTConfiguration
        fields = [
            "id",
            "code",
            "name",
            "service_category",
            "category_name",
            "sac_code",
            "supply_classification",
            "place_of_supply_rule",
            "rate_group",
            "requires_supply_confirmation",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class GSTRuleVersionSerializer(serializers.ModelSerializer):
    configuration_code = serializers.CharField(source="configuration.code", read_only=True)
    configuration_name = serializers.CharField(source="configuration.name", read_only=True)
    sac_code = serializers.CharField(source="configuration.sac_code", read_only=True)
    rate_group = serializers.CharField(source="configuration.rate_group", read_only=True)
    approved_by_email = serializers.CharField(source="approved_by.email", read_only=True, default=None)

    class Meta:
        model = GSTRuleVersion
        fields = [
            "id",
            "configuration",
            "configuration_code",
            "configuration_name",
            "sac_code",
            "rate_group",
            "version_number",
            "gst_rate",
            "cgst_rate",
            "sgst_rate",
            "igst_rate",
            "unit_rate_threshold_min",
            "unit_rate_threshold_max",
            "itc_eligible",
            "applicability_conditions",
            "itc_warning_message",
            "legal_reference",
            "effective_from",
            "effective_until",
            "approval_status",
            "verified_by_ca",
            "approved_by",
            "approved_by_email",
            "approved_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "approval_status",
            "approved_by",
            "approved_at",
            "created_at",
            "updated_at",
        ]
        validators = []
        extra_kwargs = {
            "version_number": {"required": False},
        }

    def validate(self, attrs):
        gst_rate = attrs.get("gst_rate", getattr(self.instance, "gst_rate", Decimal("0.00")))
        if gst_rate < 0 or gst_rate > 100:
            raise serializers.ValidationError({"gst_rate": "GST rate must be between 0 and 100."})

        if self.instance is None and "cgst_rate" not in attrs and "sgst_rate" not in attrs:
            half = (gst_rate / Decimal("2")).quantize(Decimal("0.01"))
            attrs["cgst_rate"] = half
            attrs["sgst_rate"] = gst_rate - half
        if self.instance is None and "igst_rate" not in attrs:
            attrs["igst_rate"] = gst_rate

        cgst = attrs.get("cgst_rate", getattr(self.instance, "cgst_rate", Decimal("0.00")))
        sgst = attrs.get("sgst_rate", getattr(self.instance, "sgst_rate", Decimal("0.00")))
        igst = attrs.get("igst_rate", getattr(self.instance, "igst_rate", Decimal("0.00")))

        if cgst + sgst != gst_rate:
            raise serializers.ValidationError("cgst_rate + sgst_rate must equal gst_rate.")
        if igst != gst_rate:
            raise serializers.ValidationError("igst_rate must equal gst_rate.")

        ef = attrs.get("effective_from", getattr(self.instance, "effective_from", None))
        eu = attrs.get("effective_until", getattr(self.instance, "effective_until", None))
        if ef and eu and eu < ef:
            raise serializers.ValidationError({"effective_until": "effective_until must be >= effective_from."})
        min_t = attrs.get("unit_rate_threshold_min", getattr(self.instance, "unit_rate_threshold_min", None))
        max_t = attrs.get("unit_rate_threshold_max", getattr(self.instance, "unit_rate_threshold_max", None))
        if min_t is not None and max_t is not None and max_t < min_t:
            raise serializers.ValidationError({"unit_rate_threshold_max": "Maximum unit price must be >= minimum unit price."})

        if self.instance is None:
            config = attrs.get("configuration")
            if config is not None:
                if "version_number" not in self.initial_data or not attrs.get("version_number"):
                    max_ver = (
                        GSTRuleVersion.objects.filter(configuration=config).aggregate(m=Max("version_number"))["m"] or 0
                    )
                    attrs["version_number"] = max_ver + 1
                elif GSTRuleVersion.objects.filter(configuration=config, version_number=attrs["version_number"]).exists():
                    raise serializers.ValidationError(
                        {"version_number": "A rule with this version number already exists for this configuration."}
                    )
        return attrs


class GSTApproveSerializer(serializers.Serializer):
    verified_by_ca = serializers.BooleanField(default=False)
    legal_reference = serializers.CharField(max_length=255, required=False, allow_blank=True)


class GSTPreviewLineSerializer(serializers.Serializer):
    configuration = serializers.IntegerField(required=False, allow_null=True)
    service = serializers.IntegerField(required=False, allow_null=True)
    service_category = serializers.IntegerField(required=False, allow_null=True)
    sac_code = serializers.CharField(required=False, allow_blank=True, allow_null=True, default="")
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2)
    discount_amount = serializers.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    gst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True)
    is_tax_overridden = serializers.BooleanField(default=False)
    is_tax_inclusive = serializers.BooleanField(default=True)
    customer_state_code = serializers.CharField(max_length=2, default="27")
    customer_gstin = serializers.CharField(max_length=15, required=False, allow_blank=True, allow_null=True, default="")
    explicit_place_of_supply = serializers.CharField(max_length=2, required=False, allow_blank=True, allow_null=True)
    place_of_supply_rule = serializers.ChoiceField(
        choices=PlaceOfSupplyRule.choices,
        default=PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
    )
    supply_classification = serializers.ChoiceField(
        choices=SupplyClassification.choices,
        default=SupplyClassification.TAXABLE,
    )
    itc_eligible = serializers.BooleanField(default=False)

    def validate(self, attrs):
        qty, price = attrs["quantity"], attrs["unit_price"]
        discount = attrs["discount_amount"]
        if qty <= 0 or price < 0 or discount < 0 or discount > qty * price:
            raise serializers.ValidationError("Quantity must be positive, and the discount must be between zero and the line value.")
        rate = attrs.get("gst_rate")
        if rate is not None and not 0 <= rate <= 100:
            raise serializers.ValidationError({"gst_rate": "GST rate must be between 0 and 100."})
        if attrs["is_tax_overridden"] and rate is None:
            raise serializers.ValidationError({"gst_rate": "Enter a rate for the tax override."})
        return attrs


class GSTCalculateBatchSerializer(serializers.Serializer):
    customer_state_code = serializers.CharField(max_length=2, default="27")
    customer_gstin = serializers.CharField(max_length=15, required=False, allow_blank=True, allow_null=True, default="")
    explicit_place_of_supply = serializers.CharField(max_length=2, required=False, allow_blank=True, allow_null=True)
    invoice_date = serializers.DateField(required=False)
    items = GSTPreviewLineSerializer(many=True)
