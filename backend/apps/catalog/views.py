from decimal import Decimal, InvalidOperation
from django.core.files.base import ContentFile
from django.utils import timezone
from django.utils.dateparse import parse_date
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from django.db.models.deletion import ProtectedError
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerOrAbove, IsStaffOrAbove, ReadAllStaffWriteManagerOrAbove
from apps.core.audit import log_audit_event
from apps.core.models import BusinessProfile
from apps.gst.engine import calculate_line_gst, find_applicable_approved_rule

from .image_utils import optimize_category_image
from .models import Resource, Service, ServiceCategory, ServiceCategoryImage
from .serializers import (
    ResourceSerializer,
    ServiceCategoryImageSerializer,
    ServiceCategoryImageUploadSerializer,
    ServiceCategorySerializer,
    ServiceSerializer,
)


class ServiceCategoryViewSet(viewsets.ModelViewSet):
    """Manage service categories (Accommodation, Food, Catering, Venue, Activities, Other)."""

    queryset = ServiceCategory.objects.all()
    serializer_class = ServiceCategorySerializer
    permission_classes = [ReadAllStaffWriteManagerOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["is_active"]
    search_fields = ["name", "code"]
    ordering_fields = ["sort_order", "name"]

    @extend_schema(request=ServiceCategoryImageUploadSerializer, responses=ServiceCategorySerializer)
    @action(
        detail=True,
        methods=["post", "delete"],
        url_path="image",
        permission_classes=[IsManagerOrAbove],
        parser_classes=[MultiPartParser, FormParser],
    )
    def manage_image(self, request, pk=None):
        """Upload, replace (POST), or remove (DELETE) a ServiceCategory photograph."""
        category = self.get_object()

        if request.method == "DELETE":
            if category.image:
                category.image.delete(save=False)
                category.image = None
                category.image_alt_text = ""
                category.save(update_fields=["image", "image_alt_text", "updated_at"])
                log_audit_event(
                    user=request.user,
                    action="DELETE",
                    model_name="ServiceCategoryImage",
                    object_id=category.id,
                    object_repr=str(category),
                    request=request,
                )
            return Response(self.get_serializer(category).data)

        serializer = ServiceCategoryImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uploaded_file = serializer.validated_data["image"]
        optimized = optimize_category_image(uploaded_file)

        if category.image:
            category.image.delete(save=False)

        category.image.save(optimized.name, optimized, save=False)
        category.image_alt_text = serializer.validated_data.get("image_alt_text") or category.name
        category.save(update_fields=["image", "image_alt_text", "updated_at"])

        log_audit_event(
            user=request.user,
            action="UPDATE",
            model_name="ServiceCategoryImage",
            object_id=category.id,
            object_repr=str(category),
            changes={"filename": category.image.name},
            request=request,
        )
        return Response(self.get_serializer(category).data, status=status.HTTP_200_OK)


class ServiceViewSet(viewsets.ModelViewSet):
    """Manage configurable services and seasonal/day-type pricing."""

    queryset = Service.objects.select_related("category").all()
    serializer_class = ServiceSerializer
    permission_classes = [ReadAllStaffWriteManagerOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["category", "unit", "is_active", "itc_eligible", "is_addon"]
    search_fields = ["name", "name_mr", "code", "sac_code", "description"]
    ordering_fields = ["id", "name", "base_price"]

    def get_queryset(self):
        qs = super().get_queryset()
        parent_cat = (self.request.query_params.get("parent_category") or "").strip().upper()
        if parent_cat:
            qs = qs.filter(parent_category_codes__icontains=parent_cat)
        return qs

    def _sync_service_tax_defaults(self, service: Service):
        rule = find_applicable_approved_rule(
            service_category_id=service.category_id,
            sac_code=service.sac_code,
            unit_price=service.base_price,
            as_of_date=timezone.localdate(),
        )
        if rule:
            fields = []
            if service.default_gst_rate != rule.gst_rate:
                service.default_gst_rate = rule.gst_rate
                fields.append("default_gst_rate")
            if not service.sac_code and rule.configuration.sac_code:
                service.sac_code = rule.configuration.sac_code
                fields.append("sac_code")
            if service.itc_eligible != rule.itc_eligible:
                service.itc_eligible = rule.itc_eligible
                fields.append("itc_eligible")
            if fields:
                service.save(update_fields=[*fields, "updated_at"])

    def perform_create(self, serializer):
        service = serializer.save()
        self._sync_service_tax_defaults(service)
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="Service",
            object_id=service.id,
            object_repr=str(service),
            request=self.request,
        )

    def perform_update(self, serializer):
        service = serializer.save()
        self._sync_service_tax_defaults(service)
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="Service",
            object_id=service.id,
            object_repr=str(service),
            request=self.request,
        )

    def perform_destroy(self, instance):
        try:
            super().perform_destroy(instance)
        except ProtectedError:
            raise ValidationError(
                "This item is already used in bookings or invoices and cannot be deleted. "
                "Deactivate it instead to hide it from new entries while preserving history."
            )


class ResourceViewSet(viewsets.ModelViewSet):
    """Manage physical inventory and occupancy status for cottages, tents, halls, and lawns."""

    queryset = Resource.objects.select_related("service").all()
    serializer_class = ResourceSerializer
    permission_classes = [ReadAllStaffWriteManagerOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["resource_type", "occupancy_status", "is_active"]
    search_fields = ["name", "code", "notes"]
    ordering_fields = ["id", "resource_type", "name", "capacity"]

    def perform_create(self, serializer):
        resource = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="Resource",
            object_id=resource.id,
            object_repr=str(resource),
            request=self.request,
        )

    def perform_update(self, serializer):
        resource = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="Resource",
            object_id=resource.id,
            object_repr=str(resource),
            request=self.request,
        )


def _sync_primary_image_to_category(gallery_item: ServiceCategoryImage) -> None:
    """Copy a gallery item's image to ServiceCategory.image when marked primary."""
    cat = gallery_item.category
    if not cat or not gallery_item.image:
        return
    ServiceCategoryImage.objects.filter(category=cat).exclude(pk=gallery_item.pk).update(
        is_primary=False
    )
    if not gallery_item.is_primary:
        gallery_item.is_primary = True
        gallery_item.save(update_fields=["is_primary"])
    gallery_item.image.open("rb")
    content = gallery_item.image.read()
    gallery_item.image.close()
    filename = gallery_item.image.name.split("/")[-1]
    if cat.image:
        cat.image.delete(save=False)
    cat.image.save(filename, ContentFile(content), save=False)
    cat.image_alt_text = gallery_item.alt_text or cat.name
    cat.save(update_fields=["image", "image_alt_text", "updated_at"])


class ServiceLookupView(APIView):
    """Resolve item/service code -> service details, default price, and applicable GST rates."""

    permission_classes = [IsStaffOrAbove]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        code = (request.query_params.get("code") or "").strip()
        if not code:
            return Response({"detail": "Query parameter 'code' is required."}, status=status.HTTP_400_BAD_REQUEST)

        svc = (
            Service.objects.select_related("category")
            .filter(code__iexact=code, is_active=True)
            .first()
        )
        if not svc:
            svc = (
                Service.objects.select_related("category")
                .filter(sac_code__iexact=code, is_active=True)
                .first()
            )
        if not svc:
            return Response({"detail": f"No active service found for code '{code}'."}, status=status.HTTP_404_NOT_FOUND)

        raw_price = request.query_params.get("unit_price")
        try:
            unit_price = Decimal(raw_price) if raw_price is not None else svc.base_price
        except (InvalidOperation, TypeError):
            unit_price = svc.base_price

        inv_date = parse_date(request.query_params.get("invoice_date", "")) or timezone.localdate()
        profile = BusinessProfile.objects.filter(is_active=True).first()
        biz_state = profile.state_code if profile else "27"
        cust_state = (request.query_params.get("customer_state_code") or biz_state).strip()

        rule = find_applicable_approved_rule(
            service_category_id=svc.category_id,
            sac_code=svc.sac_code,
            unit_price=unit_price,
            as_of_date=inv_date,
        )
        qty_raw = request.query_params.get("quantity")
        try:
            qty = Decimal(qty_raw) if qty_raw is not None else Decimal("1.00")
            if qty <= 0:
                qty = Decimal("1.00")
        except (InvalidOperation, TypeError):
            qty = Decimal("1.00")

        calc = calculate_line_gst(
            quantity=qty,
            unit_price=unit_price,
            gst_rate=svc.default_gst_rate if rule is None else None,
            is_tax_inclusive=True,
            business_state_code=biz_state,
            customer_state_code=cust_state,
            sac_code=svc.sac_code,
            itc_eligible=svc.itc_eligible,
            rule_version=rule,
        )
        return Response(
            {
                "id": svc.id,
                "code": svc.code,
                "item_code": svc.code,
                "name": svc.name,
                "service_name": svc.name,
                "description": svc.description,
                "category": svc.category_id,
                "category_name": svc.category.name,
                "gst_category_code": calc.gst_category_code or svc.category.code,
                "gst_category_name": calc.gst_category_name or svc.category.name,
                "unit": svc.unit,
                "default_price": str(svc.base_price),
                "is_tax_inclusive": True,
                "inclusive_amount": str(calc.inclusive_amount),
                "taxable_value": str(calc.taxable_value),
                "sac_code": calc.sac_code or svc.sac_code,
                "gst_rate": str(calc.gst_rate),
                "cgst_rate": str(calc.cgst_rate),
                "cgst_amount": str(calc.cgst_amount),
                "sgst_rate": str(calc.sgst_rate),
                "sgst_amount": str(calc.sgst_amount),
                "igst_rate": str(calc.igst_rate),
                "igst_amount": str(calc.igst_amount),
                "total_tax": str(calc.total_tax),
                "line_total": str(calc.line_total),
                "itc_eligible": calc.itc_eligible,
                "rule_version_id": calc.rule_version_id,
                "gst_rule_missing": rule is None,
            }
        )


class ServiceCategoryImageViewSet(viewsets.ModelViewSet):
    """Manage gallery & unassigned photos and assign/promote them to ServiceCategories."""

    queryset = ServiceCategoryImage.objects.select_related("category").all()
    serializer_class = ServiceCategoryImageSerializer
    permission_classes = [ReadAllStaffWriteManagerOrAbove]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["category", "is_primary"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("unassigned") in ("true", "1"):
            return qs.filter(category__isnull=True)
        return qs

    def create(self, request, *args, **kwargs):
        upload_ser = ServiceCategoryImageUploadSerializer(data=request.data)
        upload_ser.is_valid(raise_exception=True)
        optimized = optimize_category_image(upload_ser.validated_data["image"])
        cat_id = request.data.get("category")
        category = ServiceCategory.objects.filter(pk=cat_id).first() if cat_id else None
        is_primary = str(request.data.get("is_primary", "")).lower() in ("true", "1")

        item = ServiceCategoryImage(
            category=category,
            source_filename=upload_ser.validated_data["image"].name,
            detected_subject=request.data.get("detected_subject", ""),
            alt_text=upload_ser.validated_data.get("image_alt_text")
            or (category.name if category else "Resort photograph"),
            is_primary=is_primary,
        )
        item.image.save(optimized.name, optimized, save=False)
        item.save()

        if category and (is_primary or not category.image):
            _sync_primary_image_to_category(item)

        return Response(
            self.get_serializer(item).data,
            status=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        old_cat = serializer.instance.category
        item = serializer.save()
        if item.category is None:
            if item.is_primary:
                item.is_primary = False
                item.save(update_fields=["is_primary"])
        elif item.is_primary or not item.category.image or old_cat != item.category and not item.category.image:
            _sync_primary_image_to_category(item)

    @action(detail=True, methods=["post"], url_path="set-primary")
    def set_primary(self, request, pk=None):
        item = self.get_object()
        if not item.category:
            return Response(
                {"detail": "Assign a category before setting as main image."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        _sync_primary_image_to_category(item)
        return Response(self.get_serializer(item).data)

    def perform_destroy(self, instance):
        if instance.image:
            instance.image.delete(save=False)
        instance.delete()
