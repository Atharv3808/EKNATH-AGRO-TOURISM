from decimal import Decimal
from django.db import models
from django.db.models import Q

from .image_utils import validate_category_image


class ServiceCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    name_mr = models.CharField(max_length=120, blank=True)
    code = models.CharField(max_length=40, unique=True, db_index=True)
    description = models.TextField(blank=True)
    image = models.ImageField(
        upload_to="service_categories/",
        null=True,
        blank=True,
        validators=[validate_category_image],
    )
    image_alt_text = models.CharField(max_length=200, blank=True)
    starting_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Service categories"
        ordering = ["sort_order", "name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(starting_price__isnull=True) | Q(starting_price__gte=0),
                name="chk_service_category_starting_price_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class ServiceCategoryImage(models.Model):
    """Gallery & unassigned photographs for service categories."""

    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gallery_images",
    )
    image = models.ImageField(
        upload_to="service_category_gallery/",
        validators=[validate_category_image],
    )
    source_filename = models.CharField(max_length=255, blank=True, db_index=True)
    detected_subject = models.CharField(max_length=255, blank=True)
    alt_text = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_primary", "sort_order", "id"]

    def __str__(self) -> str:
        cat_label = self.category.name if self.category else "Unassigned"
        return f"{cat_label}: {self.source_filename or self.image.name}"


class ServiceUnit(models.TextChoices):
    NIGHT = "NIGHT", "Per Night"
    DAY = "DAY", "Per Day"
    PLATE = "PLATE", "Per Plate / Person"
    EVENT = "EVENT", "Per Event"
    HOUR = "HOUR", "Per Hour"
    UNIT = "UNIT", "Per Unit"
    FIXED = "FIXED", "Fixed"


class Service(models.Model):
    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.PROTECT,
        related_name="services",
    )
    name = models.CharField(max_length=180, db_index=True)
    name_mr = models.CharField(max_length=180, blank=True)
    code = models.CharField(max_length=50, unique=True, db_index=True)
    icon_key = models.CharField(max_length=40, blank=True)
    is_addon = models.BooleanField(default=False, db_index=True)
    parent_category_codes = models.CharField(
        max_length=255,
        blank=True,
        help_text="Comma-separated ServiceCategory codes where this quick-add sub-service chip appears.",
    )
    description = models.TextField(blank=True)
    unit = models.CharField(max_length=20, choices=ServiceUnit.choices, default=ServiceUnit.UNIT)
    base_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    weekend_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    seasonal_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    special_event_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    sac_code = models.CharField(max_length=10, blank=True, db_index=True)
    default_gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    itc_eligible = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category__sort_order", "name"]
        indexes = [
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["sac_code"]),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(base_price__gte=0), name="chk_service_base_price_nonneg"),
            models.CheckConstraint(
                condition=Q(weekend_price__isnull=True) | Q(weekend_price__gte=0),
                name="chk_service_weekend_price_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(seasonal_price__isnull=True) | Q(seasonal_price__gte=0),
                name="chk_service_seasonal_price_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(special_event_price__isnull=True) | Q(special_event_price__gte=0),
                name="chk_service_special_price_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(default_gst_rate__gte=0) & Q(default_gst_rate__lte=100),
                name="chk_service_gst_rate_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class ResourceType(models.TextChoices):
    COTTAGE = "COTTAGE", "Cottage"
    TENT = "TENT", "Tent"
    HALL = "HALL", "Hall"
    LAWN = "LAWN", "Lawn"
    OTHER = "OTHER", "Other"


class OccupancyStatus(models.TextChoices):
    AVAILABLE = "AVAILABLE", "Available"
    OCCUPIED = "OCCUPIED", "Occupied"
    MAINTENANCE = "MAINTENANCE", "Maintenance"


class Resource(models.Model):
    resource_type = models.CharField(
        max_length=20,
        choices=ResourceType.choices,
        db_index=True,
    )
    name = models.CharField(max_length=150, db_index=True)
    code = models.CharField(max_length=40, unique=True, db_index=True)
    service = models.ForeignKey(
        Service,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resources",
    )
    capacity = models.PositiveSmallIntegerField(default=2)
    base_rate = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    occupancy_status = models.CharField(
        max_length=20,
        choices=OccupancyStatus.choices,
        default=OccupancyStatus.AVAILABLE,
        db_index=True,
    )
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["resource_type", "name"]
        indexes = [
            models.Index(fields=["resource_type", "occupancy_status", "is_active"]),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(capacity__gte=1), name="chk_resource_capacity_min_1"),
            models.CheckConstraint(condition=Q(base_rate__gte=0), name="chk_resource_base_rate_nonneg"),
        ]

    def __str__(self) -> str:
        return f"{self.name} [{self.resource_type}]"
