from rest_framework import serializers
from django.utils import timezone
from apps.gst.engine import find_applicable_approved_rule

from apps.gst.models import GSTRuleVersion, RuleApprovalStatus

from .image_utils import validate_category_image
from .models import Resource, Service, ServiceCategory, ServiceCategoryImage


class ServiceCategoryImageSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = ServiceCategoryImage
        fields = [
            "id",
            "category",
            "category_name",
            "image_url",
            "source_filename",
            "detected_subject",
            "alt_text",
            "is_primary",
            "sort_order",
            "created_at",
        ]
        read_only_fields = ["id", "image_url", "category_name", "created_at"]

    def get_image_url(self, obj) -> str | None:
        if not obj.image:
            return None
        request = self.context.get("request")
        url = obj.image.url
        return request.build_absolute_uri(url) if request else url


class ServiceCategorySerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    gst_summary = serializers.SerializerMethodField()
    gallery_images = ServiceCategoryImageSerializer(many=True, read_only=True)

    class Meta:
        model = ServiceCategory
        fields = [
            "id",
            "name",
            "code",
            "description",
            "image",
            "image_url",
            "image_alt_text",
            "starting_price",
            "sort_order",
            "is_active",
            "gst_summary",
            "gallery_images",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "image_url", "gst_summary", "created_at", "updated_at"]

    def get_image_url(self, obj) -> str | None:
        if not obj.image:
            return None
        request = self.context.get("request")
        url = obj.image.url
        return request.build_absolute_uri(url) if request else url

    def get_gst_summary(self, obj) -> dict | None:
        rule = (
            GSTRuleVersion.objects.select_related("configuration")
            .filter(
                configuration__service_category=obj,
                configuration__is_active=True,
                approval_status=RuleApprovalStatus.APPROVED,
            )
            .order_by("-effective_from", "-version_number")
            .first()
        )
        if not rule:
            return None
        return {
            "sac_code": rule.configuration.sac_code,
            "gst_rate": str(rule.gst_rate),
            "cgst_rate": str(rule.cgst_rate),
            "sgst_rate": str(rule.sgst_rate),
            "igst_rate": str(rule.igst_rate),
            "itc_eligible": rule.itc_eligible,
            "itc_warning_message": rule.itc_warning_message,
        }


class ServiceCategoryImageUploadSerializer(serializers.Serializer):
    image = serializers.ImageField(validators=[validate_category_image])
    image_alt_text = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class ServiceSerializer(serializers.ModelSerializer):
    gst_summary = serializers.SerializerMethodField()
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Service
        fields = [
            "id",
            "category",
            "category_name",
            "name",
            "code",
            "description",
            "unit",
            "base_price",
            "weekend_price",
            "seasonal_price",
            "special_event_price",
            "sac_code",
            "default_gst_rate",
            "gst_summary",
            "itc_eligible",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_gst_summary(self, obj):
        rule = find_applicable_approved_rule(
            service_category_id=obj.category_id, sac_code=obj.sac_code,
            unit_price=obj.base_price, as_of_date=timezone.localdate(),
        )
        if not rule:
            return None
        return {
            "rule_version_id": rule.id, "configuration_id": rule.configuration_id,
            "gst_rate": str(rule.gst_rate), "cgst_rate": str(rule.cgst_rate),
            "sgst_rate": str(rule.sgst_rate), "igst_rate": str(rule.igst_rate),
            "sac_code": rule.configuration.sac_code, "itc_eligible": rule.itc_eligible,
            "requires_supply_confirmation": rule.configuration.requires_supply_confirmation,
        }


class ResourceSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True, default=None)

    class Meta:
        model = Resource
        fields = [
            "id",
            "resource_type",
            "name",
            "code",
            "service",
            "service_name",
            "capacity",
            "base_rate",
            "occupancy_status",
            "is_active",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
