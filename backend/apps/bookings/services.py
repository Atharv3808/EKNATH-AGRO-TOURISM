from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.catalog.models import OccupancyStatus, Resource

from .models import (
    ACTIVE_RESERVATION_STATUSES,
    Booking,
    BookingHistory,
    BookingItem,
    BookingStatus,
    LedgerEntryType,
    ResourceBlock,
)


def generate_booking_reference() -> str:
    """Generate a sequential monthly booking reference like BKG-202612-0001."""
    now = timezone.localdate()
    prefix = f"BKG-{now.strftime('%Y%m')}-"
    last_ref = (
        Booking.objects.filter(booking_reference__startswith=prefix)
        .order_by("-booking_reference")
        .values_list("booking_reference", flat=True)
        .first()
    )
    seq = 1
    if last_ref:
        try:
            seq = int(last_ref.split("-")[-1]) + 1
        except ValueError:
            seq = Booking.objects.count() + 1
    return f"{prefix}{seq:04d}"


def validate_resources_availability(
    resource_windows: list[tuple[int, object, object]],
    *,
    exclude_booking_id: int | None = None,
) -> None:
    """
    Lock requested resources and verify no overlapping active bookings or maintenance blocks exist.
    `resource_windows` is a list of (resource_id, start_datetime, end_datetime).
    """
    if not resource_windows:
        return

    resource_ids = sorted({rw[0] for rw in resource_windows})
    resources = {
        r.id: r
        for r in Resource.objects.select_for_update().filter(id__in=resource_ids)
    }

    for resource_id, start_dt, end_dt in resource_windows:
        resource = resources.get(resource_id)
        if not resource:
            raise ValidationError({"items": f"Resource ID {resource_id} does not exist."})
        if not resource.is_active:
            raise ValidationError({"items": f"Resource '{resource.name}' is inactive."})
        if resource.occupancy_status == OccupancyStatus.MAINTENANCE:
            raise ValidationError(
                {"items": f"Resource '{resource.name}' is currently under maintenance."}
            )

        # Check overlapping ResourceBlock
        block_conflict = ResourceBlock.objects.filter(
            resource_id=resource_id,
            is_active=True,
            start_datetime__lt=end_dt,
            end_datetime__gt=start_dt,
        ).first()
        if block_conflict:
            raise ValidationError(
                {
                    "items": (
                        f"Resource '{resource.name}' is blocked for maintenance/hold "
                        f"({block_conflict.reason}) during the requested period."
                    )
                }
            )

        # Check overlapping BookingItems on active reservations
        qs = BookingItem.objects.filter(
            resource_id=resource_id,
            booking__deleted_at__isnull=True,
            booking__status__in=ACTIVE_RESERVATION_STATUSES,
            start_datetime__lt=end_dt,
            end_datetime__gt=start_dt,
        )
        if exclude_booking_id is not None:
            qs = qs.exclude(booking_id=exclude_booking_id)

        conflict = qs.select_related("booking").first()
        if conflict:
            raise ValidationError(
                {
                    "items": (
                        f"Resource '{resource.name}' is already reserved under booking "
                        f"{conflict.booking.booking_reference} ({conflict.booking.status})."
                    )
                }
            )


def recalculate_booking_totals(booking: Booking, *, update_agreed_if_matching: bool = False) -> Booking:
    """Recalculate estimated_value and ledger totals from persisted items & ledger entries."""
    old_estimated = booking.estimated_value
    items_sum = booking.items.aggregate(total=Sum("line_total"))["total"] or Decimal("0.00")
    booking.estimated_value = Decimal(items_sum).quantize(Decimal("0.01"))
    if update_agreed_if_matching or booking.agreed_value == old_estimated:
        booking.agreed_value = booking.estimated_value

    adv = (
        booking.ledger_entries.filter(entry_type=LedgerEntryType.ADVANCE).aggregate(
            total=Sum("amount")
        )["total"]
        or Decimal("0.00")
    )
    addl = (
        booking.ledger_entries.filter(
            entry_type__in=[LedgerEntryType.PARTIAL_PAYMENT, LedgerEntryType.FINAL_PAYMENT]
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    refunds = (
        booking.ledger_entries.filter(
            entry_type__in=[LedgerEntryType.REFUND, LedgerEntryType.ADJUSTMENT]
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    booking.advance_received = Decimal(adv).quantize(Decimal("0.01"))
    booking.additional_received = Decimal(addl).quantize(Decimal("0.01"))
    booking.refunded_amount = Decimal(refunds).quantize(Decimal("0.01"))
    booking.save(
        update_fields=[
            "estimated_value",
            "agreed_value",
            "advance_received",
            "additional_received",
            "refunded_amount",
            "updated_at",
        ]
    )
    return booking


def record_booking_history(
    booking: Booking,
    *,
    action: str,
    actor=None,
    from_status: str = "",
    to_status: str = "",
    notes: str = "",
    metadata: dict | None = None,
) -> BookingHistory:
    return BookingHistory.objects.create(
        booking=booking,
        action=action,
        from_status=from_status,
        to_status=to_status,
        notes=notes,
        metadata=metadata or {},
        actor=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
    )


def update_booking_resources_occupancy(booking: Booking, new_status: str) -> None:
    """Update assigned resources' occupancy_status when checking in or out."""
    resource_ids = list(
        booking.items.filter(resource__isnull=False).values_list("resource_id", flat=True)
    )
    if not resource_ids:
        return
    Resource.objects.filter(id__in=resource_ids).exclude(
        occupancy_status=OccupancyStatus.MAINTENANCE
    ).update(occupancy_status=new_status)
