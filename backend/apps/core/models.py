from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from .validators import (
    validate_gstin,
    validate_gstin_state_consistency,
    validate_indian_mobile,
    validate_pin_code,
)


class BusinessProfile(models.Model):
    business_name = models.CharField(max_length=200, default="Eknath Agro Tourism")
    legal_entity_name = models.CharField(max_length=200, default="Shelke Udyog Samuh")
    gstin = models.CharField(max_length=15, validators=[validate_gstin], default="27ADGFS3125H1Z4")
    address = models.TextField(
        default="Lonand, Khandala Naka, Tal. Khandala, Dist. Satara – 415521, Maharashtra"
    )
    city = models.CharField(max_length=100, default="Lonand")
    state = models.CharField(max_length=100, default="Maharashtra")
    state_code = models.CharField(max_length=2, default="27")
    pin_code = models.CharField(max_length=6, validators=[validate_pin_code], default="415521")
    contact_number = models.CharField(
        max_length=15, validators=[validate_indian_mobile], default="8689800199"
    )
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    bank_name = models.CharField(max_length=150, blank=True)
    bank_account_number = models.CharField(max_length=50, blank=True)
    bank_ifsc = models.CharField(max_length=20, blank=True)
    upi_id = models.CharField(max_length=100, blank=True)
    authorized_signatory = models.CharField(max_length=150, blank=True)
    terms_and_conditions = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_active", "id"]

    def clean(self):
        super().clean()
        validate_gstin_state_consistency(self.gstin, self.state_code)

    def __str__(self) -> str:
        return f"{self.business_name} ({self.gstin})"


class BusinessSettings(models.Model):
    business_profile = models.OneToOneField(
        BusinessProfile,
        on_delete=models.CASCADE,
        related_name="settings",
    )
    invoice_prefix = models.CharField(max_length=20, default="EAT")
    invoice_number_padding = models.PositiveSmallIntegerField(default=4)
    currency = models.CharField(max_length=10, default="INR")
    currency_symbol = models.CharField(max_length=5, default="₹")
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    backup_enabled = models.BooleanField(default=True)
    backup_retention_days = models.PositiveSmallIntegerField(default=30)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Business settings"
        constraints = [
            models.CheckConstraint(
                condition=Q(invoice_number_padding__gte=3) & Q(invoice_number_padding__lte=8),
                name="chk_invoice_padding_range",
            ),
            models.CheckConstraint(
                condition=Q(backup_retention_days__gte=1),
                name="chk_backup_retention_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"Settings for {self.business_profile.business_name}"


class FinancialYear(models.Model):
    code = models.CharField(max_length=15, unique=True, help_text="e.g. 2026-27")
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=False, db_index=True)
    invoice_sequence = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gt=F("start_date")),
                name="chk_fy_end_after_start",
            ),
            models.UniqueConstraint(
                fields=["is_active"],
                condition=Q(is_active=True),
                name="uniq_single_active_financial_year",
            ),
        ]

    def clean(self):
        super().clean()
        if self.start_date and self.end_date:
            if self.end_date <= self.start_date:
                raise ValidationError("End date must be after start date.")
            if self.start_date.month != 4 or self.start_date.day != 1:
                raise ValidationError("Indian financial year must start on April 1.")
            if self.end_date.month != 3 or self.end_date.day != 31:
                raise ValidationError("Indian financial year must end on March 31.")

    def __str__(self) -> str:
        return f"FY {self.code} ({'Active' if self.is_active else 'Inactive'})"


class AuditLog(models.Model):
    ACTION_CHOICES = [
        ("CREATE", "Create"),
        ("UPDATE", "Update"),
        ("DELETE", "Delete"),
        ("LOGIN", "Login"),
        ("LOGOUT", "Logout"),
        ("ACTIVATE", "Activate"),
        ("APPROVE", "Approve"),
        ("CANCEL", "Cancel"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, db_index=True)
    model_name = models.CharField(max_length=100, db_index=True)
    object_id = models.CharField(max_length=64, blank=True, db_index=True)
    object_repr = models.CharField(max_length=255, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["model_name", "object_id"]),
            models.Index(fields=["user", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"[{self.created_at}] {self.action} {self.model_name} ({self.object_id})"
