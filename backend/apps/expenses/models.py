from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class ExpenseCategory(models.TextChoices):
    FOOD_GROCERIES = "FOOD_GROCERIES", "Food and Groceries"
    STAFF_SALARY = "STAFF_SALARY", "Staff Salary"
    ELECTRICITY = "ELECTRICITY", "Electricity"
    WATER = "WATER", "Water"
    MAINTENANCE = "MAINTENANCE", "Maintenance"
    TRANSPORTATION = "TRANSPORTATION", "Transportation"
    MARKETING = "MARKETING", "Marketing"
    REPAIRS = "REPAIRS", "Repairs"
    VENDOR_PAYMENT = "VENDOR_PAYMENT", "Vendor Payments"
    OTHER = "OTHER", "Other Expenses"


class ExpensePaymentMethod(models.TextChoices):
    CASH = "CASH", "Cash"
    UPI = "UPI", "UPI"
    BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
    CARD = "CARD", "Card"
    CREDIT = "CREDIT", "On Credit / Payable"


def validate_attachment_file(file_obj):
    max_bytes = 5 * 1024 * 1024
    if file_obj.size > max_bytes:
        raise ValidationError("Attachment size cannot exceed 5 MB.")
    allowed_exts = (".pdf", ".jpg", ".jpeg", ".png", ".webp")
    if not file_obj.name.lower().endswith(allowed_exts):
        raise ValidationError("Allowed file types: PDF, JPG, JPEG, PNG, WEBP.")


class Expense(models.Model):
    expense_reference = models.CharField(max_length=32, unique=True, db_index=True)
    expense_date = models.DateField(default=timezone.localdate, db_index=True)
    category = models.CharField(
        max_length=30,
        choices=ExpenseCategory.choices,
        default=ExpenseCategory.OTHER,
        db_index=True,
    )
    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="expenses",
    )
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    gst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    is_itc_eligible = models.BooleanField(default=False, db_index=True)
    payment_method = models.CharField(
        max_length=20,
        choices=ExpensePaymentMethod.choices,
        default=ExpensePaymentMethod.CASH,
    )
    reference_number = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_expenses",
    )
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-expense_date", "-id"]
        indexes = [
            models.Index(fields=["category", "expense_date"]),
            models.Index(fields=["vendor", "expense_date"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0) & Q(gst_amount__gte=0),
                name="chk_expense_amounts_valid",
            ),
        ]

    @property
    def total_amount(self) -> Decimal:
        return (self.amount + self.gst_amount).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.expense_reference} - {self.description} (₹{self.total_amount})"


class ExpenseAttachment(models.Model):
    expense = models.ForeignKey(
        Expense,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    file = models.FileField(
        upload_to="expense_receipts/%Y/%m/",
        validators=[validate_attachment_file],
    )
    original_filename = models.CharField(max_length=255, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.original_filename or self.file.name


class VendorPayment(models.Model):
    payment_reference = models.CharField(max_length=32, unique=True, db_index=True)
    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        related_name="vendor_payments",
    )
    expense = models.ForeignKey(
        Expense,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vendor_payments",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(
        max_length=20,
        choices=ExpensePaymentMethod.choices,
        default=ExpensePaymentMethod.BANK_TRANSFER,
    )
    transaction_reference = models.CharField(max_length=120, blank=True)
    payment_date = models.DateField(default=timezone.localdate, db_index=True)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="chk_vendor_payment_pos"),
        ]

    def __str__(self) -> str:
        return f"{self.payment_reference} -> {self.vendor.name} (₹{self.amount})"
