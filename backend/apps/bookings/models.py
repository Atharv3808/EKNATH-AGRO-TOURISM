from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class BookingKind(models.TextChoices):
    OVERNIGHT = "OVERNIGHT", "Overnight Stay"
    DAY_PICNIC = "DAY_PICNIC", "Day Picnic"
    EVENT = "EVENT", "Event / Hall / Lawn"
    CATERING = "CATERING", "Food & Catering"


class BookingScope(models.TextChoices):
    INDIVIDUAL = "INDIVIDUAL", "Individual"
    GROUP = "GROUP", "Group"


class BookingStatus(models.TextChoices):
    ENQUIRY = "ENQUIRY", "Enquiry"
    TENTATIVE = "TENTATIVE", "Tentative"
    CONFIRMED = "CONFIRMED", "Confirmed"
    CHECKED_IN = "CHECKED_IN", "Checked In"
    CHECKED_OUT = "CHECKED_OUT", "Checked Out"
    CANCELLED = "CANCELLED", "Cancelled"
    NO_SHOW = "NO_SHOW", "No Show"


ACTIVE_RESERVATION_STATUSES = (
    BookingStatus.TENTATIVE,
    BookingStatus.CONFIRMED,
    BookingStatus.CHECKED_IN,
)


class Booking(models.Model):
    booking_reference = models.CharField(max_length=32, unique=True, db_index=True)
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    booking_kind = models.CharField(
        max_length=20,
        choices=BookingKind.choices,
        default=BookingKind.OVERNIGHT,
        db_index=True,
    )
    booking_scope = models.CharField(
        max_length=20,
        choices=BookingScope.choices,
        default=BookingScope.INDIVIDUAL,
    )
    status = models.CharField(
        max_length=20,
        choices=BookingStatus.choices,
        default=BookingStatus.ENQUIRY,
        db_index=True,
    )
    booking_date = models.DateField(default=timezone.localdate, db_index=True)
    start_datetime = models.DateTimeField(db_index=True)
    end_datetime = models.DateTimeField(db_index=True)

    guest_count = models.PositiveSmallIntegerField(default=1)
    confirmed_guest_count = models.PositiveSmallIntegerField(null=True, blank=True)
    special_requirements = models.TextField(blank=True)
    internal_notes = models.TextField(blank=True)

    # Check-in / Check-out tracking
    actual_check_in_at = models.DateTimeField(null=True, blank=True)
    actual_check_out_at = models.DateTimeField(null=True, blank=True)
    check_in_notes = models.TextField(blank=True)
    check_out_notes = models.TextField(blank=True)
    checked_in_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="checked_in_bookings",
    )
    checked_out_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="checked_out_bookings",
    )

    # Cancellation tracking
    cancellation_reason = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    # Booking-level financial ledger (distinct from GST invoices)
    estimated_value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    agreed_value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    advance_received = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    additional_received = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    refunded_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_bookings",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_bookings",
    )
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_datetime", "-id"]
        indexes = [
            models.Index(fields=["status", "start_datetime"]),
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["booking_date", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_datetime__gt=F("start_datetime")),
                name="chk_booking_end_after_start",
            ),
            models.CheckConstraint(
                condition=Q(guest_count__gte=1),
                name="chk_booking_guest_count_min_1",
            ),
            models.CheckConstraint(
                condition=Q(estimated_value__gte=0)
                & Q(agreed_value__gte=0)
                & Q(advance_received__gte=0)
                & Q(additional_received__gte=0)
                & Q(refunded_amount__gte=0),
                name="chk_booking_monetary_nonneg",
            ),
        ]

    @property
    def total_collected(self) -> Decimal:
        return (self.advance_received + self.additional_received - self.refunded_amount).quantize(
            Decimal("0.01")
        )

    @property
    def outstanding_amount(self) -> Decimal:
        return (self.agreed_value - self.total_collected).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.booking_reference} ({self.status})"


class BookingItem(models.Model):
    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="items",
    )
    service = models.ForeignKey(
        "catalog.Service",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="booking_items",
    )
    resource = models.ForeignKey(
        "catalog.Resource",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="booking_items",
    )
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    line_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    start_datetime = models.DateTimeField(db_index=True)
    end_datetime = models.DateTimeField(db_index=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["resource", "start_datetime", "end_datetime"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_datetime__gt=F("start_datetime")),
                name="chk_booking_item_end_after_start",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0) & Q(unit_price__gte=0) & Q(line_total__gte=0),
                name="chk_booking_item_amounts_valid",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.resource_id and not self.service_id and getattr(self.resource, "service_id", None):
            self.service_id = self.resource.service_id
        self.line_total = (Decimal(self.quantity) * Decimal(self.unit_price) - Decimal(self.discount_amount)).quantize(
            Decimal("0.01")
        )
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.description} x {self.quantity}"


class LedgerEntryType(models.TextChoices):
    ADVANCE = "ADVANCE", "Advance"
    PARTIAL_PAYMENT = "PARTIAL_PAYMENT", "Partial Payment"
    FINAL_PAYMENT = "FINAL_PAYMENT", "Final Payment"
    REFUND = "REFUND", "Refund"
    ADJUSTMENT = "ADJUSTMENT", "Cancellation Adjustment"


class PaymentMethod(models.TextChoices):
    CASH = "CASH", "Cash"
    UPI = "UPI", "UPI"
    BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
    CARD = "CARD", "Card"
    OTHER = "OTHER", "Other"


class BookingLedgerEntry(models.Model):
    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="ledger_entries",
    )
    entry_type = models.CharField(
        max_length=24,
        choices=LedgerEntryType.choices,
        db_index=True,
    )
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    transaction_reference = models.CharField(max_length=120, blank=True, db_index=True)
    entry_date = models.DateTimeField(default=timezone.now, db_index=True)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="booking_ledger_entries",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-entry_date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="chk_booking_ledger_amount_pos",
            ),
            models.UniqueConstraint(
                fields=["payment_method", "transaction_reference"],
                condition=~Q(transaction_reference=""),
                name="uniq_booking_ledger_method_txref",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.booking.booking_reference} | {self.entry_type} | ₹{self.amount}"


class BookingHistory(models.Model):
    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="history",
    )
    action = models.CharField(max_length=50)
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20, blank=True)
    notes = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="booking_history_entries",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.booking.booking_reference}: {self.action}"


class ResourceBlock(models.Model):
    resource = models.ForeignKey(
        "catalog.Resource",
        on_delete=models.CASCADE,
        related_name="blocks",
    )
    start_datetime = models.DateTimeField(db_index=True)
    end_datetime = models.DateTimeField(db_index=True)
    reason = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resource_blocks",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_datetime"]
        indexes = [
            models.Index(fields=["resource", "is_active", "start_datetime", "end_datetime"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_datetime__gt=F("start_datetime")),
                name="chk_resource_block_end_after_start",
            ),
        ]

    def __str__(self) -> str:
        return f"Block {self.resource.name}: {self.start_datetime} - {self.end_datetime}"
