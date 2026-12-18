from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import F, Q


class SupplyClassification(models.TextChoices):
    TAXABLE = "TAXABLE", "Taxable"
    EXEMPT = "EXEMPT", "Exempt"
    NIL_RATED = "NIL_RATED", "Nil Rated"
    ZERO_RATED = "ZERO_RATED", "Zero Rated"
    COMPOSITE = "COMPOSITE", "Composite Supply"
    MIXED = "MIXED", "Mixed Supply"


class PlaceOfSupplyRule(models.TextChoices):
    IMMOVABLE_OR_PERFORMANCE = (
        "IMMOVABLE_OR_PERFORMANCE",
        "Location of Property / Performance (IGST Sec 12(3)/12(4))",
    )
    RECIPIENT_LOCATION = (
        "RECIPIENT_LOCATION",
        "Recipient Location for Registered B2B (IGST Sec 12(2)/12(7))",
    )


class RuleApprovalStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    PENDING_APPROVAL = "PENDING_APPROVAL", "Pending Approval"
    APPROVED = "APPROVED", "Approved & Active"
    RETIRED = "RETIRED", "Retired"


class GSTConfiguration(models.Model):
    code = models.CharField(max_length=50, unique=True, db_index=True)
    name = models.CharField(max_length=150)
    service_category = models.ForeignKey(
        "catalog.ServiceCategory",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="gst_configurations",
    )
    sac_code = models.CharField(max_length=10, db_index=True)
    supply_classification = models.CharField(
        max_length=20,
        choices=SupplyClassification.choices,
        default=SupplyClassification.TAXABLE,
    )
    place_of_supply_rule = models.CharField(
        max_length=32,
        choices=PlaceOfSupplyRule.choices,
        default=PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
    )
    rate_group = models.CharField(max_length=50, blank=True, db_index=True,
        help_text="Shared only by configurations representing slabs of the same service.")
    requires_supply_confirmation = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]
        verbose_name = "GST Configuration"
        verbose_name_plural = "GST Configurations"

    def __str__(self) -> str:
        return f"{self.code} - {self.name} (SAC {self.sac_code})"


class GSTRuleVersion(models.Model):
    configuration = models.ForeignKey(
        GSTConfiguration,
        on_delete=models.CASCADE,
        related_name="rule_versions",
    )
    version_number = models.PositiveSmallIntegerField(default=1)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    cgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    sgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    igst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))

    unit_rate_threshold_min = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    unit_rate_threshold_max = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )

    itc_eligible = models.BooleanField(default=False)
    itc_warning_message = models.CharField(
        max_length=255,
        blank=True,
        default="Input Tax Credit (ITC) is not available under this applicable tax scheme. Verify eligibility before claiming ITC.",
    )
    applicability_conditions = models.TextField(blank=True)
    legal_reference = models.CharField(max_length=255, blank=True)

    effective_from = models.DateField(db_index=True)
    effective_until = models.DateField(null=True, blank=True, db_index=True)

    approval_status = models.CharField(
        max_length=20,
        choices=RuleApprovalStatus.choices,
        default=RuleApprovalStatus.DRAFT,
        db_index=True,
    )
    verified_by_ca = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_gst_rules",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_gst_rules",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-effective_from", "-version_number"]
        unique_together = [("configuration", "version_number")]
        indexes = [
            models.Index(fields=["configuration", "approval_status", "effective_from"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(gst_rate__gte=0) & Q(gst_rate__lte=100),
                name="chk_gst_rule_rate_range",
            ),
            models.CheckConstraint(
                condition=Q(effective_until__isnull=True) | Q(effective_until__gte=F("effective_from")),
                name="chk_gst_rule_effective_dates",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.configuration.code} v{self.version_number} ({self.gst_rate}% - {self.approval_status})"
