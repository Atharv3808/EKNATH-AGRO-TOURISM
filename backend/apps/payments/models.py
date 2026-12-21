from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentType(models.TextChoices):
    ADVANCE = "ADVANCE", "Advance"
    PARTIAL = "PARTIAL", "Partial Payment"
    FINAL = "FINAL", "Final Payment"
    REFUND = "REFUND", "Refund"


class PaymentMethod(models.TextChoices):
    CASH = "CASH", "Cash"
    UPI = "UPI", "UPI"
    BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
    CARD = "CARD", "Card"
    OTHER = "OTHER", "Other"


class Payment(models.Model):
    payment_reference = models.CharField(max_length=32, unique=True, db_index=True)
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payments",
    )
    payment_type = models.CharField(
        max_length=20,
        choices=PaymentType.choices,
        default=PaymentType.FINAL,
        db_index=True,
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
        db_index=True,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    transaction_id = models.CharField(max_length=120, blank=True, db_index=True)
    payment_date = models.DateTimeField(default=timezone.now, db_index=True)
    notes = models.TextField(blank=True)
    is_reconciled = models.BooleanField(default=False)
    submission_key = models.UUIDField(null=True, editable=False)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_payments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-payment_date", "-id"]
        indexes = [
            models.Index(fields=["customer", "payment_date"]),
            models.Index(fields=["payment_method", "payment_date"]),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="chk_payment_amount_pos"),
            models.UniqueConstraint(
                fields=["payment_method", "transaction_id"],
                condition=~Q(transaction_id=""),
                name="uniq_payment_method_txid",
            ),
            models.UniqueConstraint(fields=["submission_key"], name="uniq_payment_submission_key"),
        ]

    def __str__(self) -> str:
        return f"{self.payment_reference} ({self.payment_type} ₹{self.amount})"


class PaymentAllocation(models.Model):
    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name="allocations",
    )
    invoice = models.ForeignKey(
        "billing.Invoice",
        on_delete=models.PROTECT,
        related_name="payment_allocations",
    )
    allocated_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        unique_together = [("payment", "invoice")]
        constraints = [
            models.CheckConstraint(
                condition=Q(allocated_amount__gt=0),
                name="chk_payment_alloc_pos",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.payment.payment_reference} -> {self.invoice} (₹{self.allocated_amount})"
