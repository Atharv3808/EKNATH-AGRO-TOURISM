from django.core.files.base import ContentFile
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.permissions import IsManagerOrAbove, ReadAllStaffWriteManagerOrAbove
from apps.core.audit import log_audit_event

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
    filterset_fields = ["category", "unit", "is_active", "itc_eligible"]
    search_fields = ["name", "code", "sac_code", "description"]
    ordering_fields = ["id", "name", "base_price"]

    def perform_create(self, serializer):
        service = serializer.save()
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
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="Service",
            object_id=service.id,
            object_repr=str(service),
            request=self.request,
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
