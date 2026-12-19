from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.billing.models import Invoice, InvoiceStatus
from apps.billing.services import recalculate_invoice_totals
from apps.bookings.models import BookingLedgerEntry, LedgerEntryType
from apps.bookings.services import recalculate_booking_totals, record_booking_history

from .models import Payment, PaymentAllocation, PaymentType


def generate_payment_reference() -> str:
    now = timezone.localdate()
    prefix = f"PAY-{now.strftime('%Y%m')}-"
    last_ref = (
        Payment.objects.filter(payment_reference__startswith=prefix)
        .order_by("-payment_reference")
        .values_list("payment_reference", flat=True)
        .first()
    )
    seq = 1
    if last_ref:
        try:
            seq = int(last_ref.split("-")[-1]) + 1
        except ValueError:
            seq = Payment.objects.count() + 1
    return f"{prefix}{seq:04d}"


@transaction.atomic
def apply_payment_allocations(payment: Payment, allocations_data: list[dict]) -> Payment:
    """
    Atomically allocate a Payment across one or more issued Invoices
    and update each Invoice's paid_amount, balance_due, and status.
    """
    if not allocations_data:
        return payment

    total_alloc = sum((Decimal(a["allocated_amount"]) for a in allocations_data), Decimal("0.00"))
    if total_alloc > payment.amount:
        raise ValidationError(
            f"Total allocated amount (₹{total_alloc}) exceeds payment amount (₹{payment.amount})."
        )

    for alloc in allocations_data:
        invoice = Invoice.objects.select_for_update().get(pk=alloc["invoice"].id)
        if invoice.customer_id != payment.customer_id:
            raise ValidationError(
                f"Invoice {invoice} belongs to a different customer."
            )
        if invoice.status in (InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED):
            raise ValidationError(
                f"Cannot allocate payment to a {invoice.status} invoice ({invoice})."
            )

        amt = Decimal(alloc["allocated_amount"])
        if payment.payment_type != PaymentType.REFUND and amt > invoice.balance_due:
            raise ValidationError(
                f"Allocation ₹{amt} exceeds balance due ₹{invoice.balance_due} on {invoice}."
            )

        PaymentAllocation.objects.create(
            payment=payment,
            invoice=invoice,
            allocated_amount=amt,
        )

        # Recalculate invoice paid_amount from all non-refund allocations minus refund allocations
        pos_sum = (
            invoice.payment_allocations.exclude(payment__payment_type=PaymentType.REFUND).aggregate(
                total=Sum("allocated_amount")
            )["total"]
            or Decimal("0.00")
        )
        neg_sum = (
            invoice.payment_allocations.filter(payment__payment_type=PaymentType.REFUND).aggregate(
                total=Sum("allocated_amount")
            )["total"]
            or Decimal("0.00")
        )
        invoice.paid_amount = max(Decimal("0.00"), Decimal(pos_sum) - Decimal(neg_sum))
        invoice.save(update_fields=["paid_amount"])
        recalculate_invoice_totals(invoice)

        settled = invoice.advance_received + invoice.paid_amount
        if invoice.grand_total > 0 and settled >= invoice.grand_total:
            invoice.status = InvoiceStatus.PAID
        elif settled > 0:
            invoice.status = InvoiceStatus.PARTIALLY_PAID
        else:
            invoice.status = InvoiceStatus.ISSUED
        invoice.save(update_fields=["status", "updated_at"])

        # Keep booking financial ledger synchronized when payment is linked to a booking invoice
        target_booking = payment.booking or invoice.booking
        if target_booking is not None:
            ledger_type_map = {
                PaymentType.ADVANCE: LedgerEntryType.ADVANCE,
                PaymentType.PARTIAL: LedgerEntryType.PARTIAL_PAYMENT,
                PaymentType.FINAL: LedgerEntryType.FINAL_PAYMENT,
                PaymentType.REFUND: LedgerEntryType.REFUND,
            }
            ledger_type = ledger_type_map.get(payment.payment_type, LedgerEntryType.PARTIAL_PAYMENT)
            tx_ref = payment.transaction_id or payment.payment_reference
            already_logged = BookingLedgerEntry.objects.filter(
                booking=target_booking,
                payment_method=payment.payment_method,
                transaction_reference=tx_ref,
            ).exists()
            if not already_logged:
                BookingLedgerEntry.objects.create(
                    booking=target_booking,
                    entry_type=ledger_type,
                    payment_method=payment.payment_method,
                    amount=amt,
                    transaction_reference=tx_ref,
                    entry_date=payment.payment_date,
                    notes=payment.notes or f"Synced from payment {payment.payment_reference} ({invoice.invoice_number or invoice.draft_reference})",
                    recorded_by=payment.recorded_by,
                )
                recalculate_booking_totals(target_booking)
                record_booking_history(
                    target_booking,
                    action=f"LEDGER_{ledger_type}",
                    actor=payment.recorded_by,
                    from_status=target_booking.status,
                    to_status=target_booking.status,
                    notes=f"{ledger_type} of ₹{amt} via {payment.payment_method} ({payment.payment_reference})",
                )

    return payment
