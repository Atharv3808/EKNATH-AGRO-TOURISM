from django.db import models
from django.utils import timezone

from apps.core.validators import (
    validate_gstin,
    validate_gstin_state_consistency,
    validate_indian_mobile,
)


class Vendor(models.Model):
    name = models.CharField(max_length=200, db_index=True)
    contact_person = models.CharField(max_length=150, blank=True)
    mobile = models.CharField(max_length=15, validators=[validate_indian_mobile], db_index=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, default="Maharashtra")
    state_code = models.CharField(max_length=2, default="27")
    gstin = models.CharField(max_length=15, blank=True, validators=[validate_gstin], db_index=True)
    category = models.CharField(max_length=100, blank=True, db_index=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [
            models.Index(fields=["name", "mobile"]),
            models.Index(fields=["category", "is_active"]),
        ]

    def clean(self):
        super().clean()
        if self.gstin:
            self.gstin = self.gstin.strip().upper()
            validate_gstin_state_consistency(self.gstin, self.state_code)

    def soft_delete(self):
        self.is_active = False
        self.deleted_at = timezone.now()
        self.save(update_fields=["is_active", "deleted_at", "updated_at"])

    def __str__(self) -> str:
        return f"{self.name} ({self.mobile})"
