import uuid
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.core.audit import log_audit_event
from apps.core.models import BusinessProfile, BusinessSettings, FinancialYear
from apps.gst.engine import calculate_line_gst, find_applicable_approved_rule, round_currency, round_invoice_total
from apps.gst.models import GSTRuleVersion, PlaceOfSupplyRule

from .models import (
    Invoice,
    InvoiceItem,
    InvoiceStatus,
    InvoiceTaxSnapshot,
    InvoiceTemplateConfig,
    InvoiceType,
    SupplyType,
)
from .utils import amount_to_indian_words


def generate_draft_reference() -> str:
    return f"DRAFT-{uuid.uuid4().hex[:10].upper()}"


def recalculate_invoice_totals(invoice: Invoice) -> Invoice:
    items = list(invoice.items.all())
    subtotal = Decimal("0.00")
    discount_total = Decimal("0.00")
    taxable_total = Decimal("0.00")
    cgst_total = Decimal("0.00")
    sgst_total = Decimal("0.00")
    igst_total = Decimal("0.00")
    line_sum = Decimal("0.00")

    for it in items:
        subtotal += round_currency(it.quantity * it.unit_price)
        discount_total += it.discount_amount
        taxable_total += it.taxable_value
        cgst_total += it.cgst_amount
        sgst_total += it.sgst_amount
        igst_total += it.igst_amount
        line_sum += it.line_total

    rounded_grand, round_off = round_invoice_total(line_sum)

    invoice.subtotal_amount = round_currency(subtotal)
    invoice.discount_amount = round_currency(discount_total)
    invoice.taxable_amount = round_currency(taxable_total)
    invoice.cgst_amount = round_currency(cgst_total)
    invoice.sgst_amount = round_currency(sgst_total)
    invoice.igst_amount = round_currency(igst_total)
    invoice.round_off_amount = round_off
    invoice.grand_total = rounded_grand
    invoice.amount_in_words = amount_to_indian_words(rounded_grand)

    settled = round_currency(invoice.advance_received + invoice.paid_amount)
    invoice.balance_due = max(Decimal("0.00"), round_currency(rounded_grand - settled))

    invoice.save(
        update_fields=[
            "subtotal_amount",
            "discount_amount",
            "taxable_amount",
            "cgst_amount",
            "sgst_amount",
            "igst_amount",
            "round_off_amount",
            "grand_total",
            "amount_in_words",
            "balance_due",
            "updated_at",
        ]
    )
    return invoice


@transaction.atomic
def issue_invoice(invoice: Invoice, user) -> Invoice:
    """
    Atomically assign a sequential FY-based invoice number using SELECT FOR UPDATE,
    lock tax rules into InvoiceTaxSnapshot, and mark invoice ISSUED.
    """
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if invoice.status != InvoiceStatus.DRAFT:
        raise ValidationError(f"Only DRAFT invoices can be issued (current: {invoice.status}).")
    if not invoice.items.exists():
        raise ValidationError("Cannot issue an invoice with zero line items.")

    fy = FinancialYear.objects.select_for_update().get(pk=invoice.financial_year_id)
    if not fy.is_active:
        raise ValidationError(f"Financial year {fy.code} is not active.")

    profile = BusinessProfile.objects.filter(is_active=True).first()
    settings_obj = getattr(profile, "settings", None) if profile else None
    prefix = settings_obj.invoice_prefix if settings_obj else "EAT"
    padding = settings_obj.invoice_number_padding if settings_obj else 4

    if invoice.invoice_type == InvoiceType.CREDIT_NOTE:
        doc_prefix = f"{prefix}-CN"
    elif invoice.invoice_type == InvoiceType.DEBIT_NOTE:
        doc_prefix = f"{prefix}-DN"
    else:
        doc_prefix = prefix

    fy.invoice_sequence += 1
    fy.save(update_fields=["invoice_sequence", "updated_at"])

    invoice.invoice_number = f"{doc_prefix}/{fy.code}/{fy.invoice_sequence:0{padding}d}"
    recalculate_invoice_totals(invoice)

    settled = invoice.advance_received + invoice.paid_amount
    if invoice.grand_total > 0 and settled >= invoice.grand_total:
        invoice.status = InvoiceStatus.PAID
    elif settled > 0:
        invoice.status = InvoiceStatus.PARTIALLY_PAID
    else:
        invoice.status = InvoiceStatus.ISSUED

    invoice.issued_at = timezone.now()
    invoice.issued_by = user
    cust = invoice.customer
    cust_addr_parts = [p for p in [cust.address, cust.city, cust.state] if p]
    invoice.customer_snapshot = {
        "name": cust.name,
        "mobile": cust.mobile,
        "alternate_mobile": getattr(cust, "alternate_mobile", ""),
        "email": cust.email,
        "address": ", ".join(cust_addr_parts),
        "gstin": cust.gstin or "",
        "state": cust.state,
        "state_code": cust.state_code,
    }
    tpl = InvoiceTemplateConfig.get_active()
    invoice.template_snapshot = tpl.to_snapshot()
    if profile and not invoice.terms_and_conditions:
        invoice.terms_and_conditions = tpl.terms_and_conditions or profile.terms_and_conditions
    invoice.save(
        update_fields=[
            "invoice_number",
            "status",
            "issued_at",
            "issued_by",
            "terms_and_conditions",
            "customer_snapshot",
            "template_snapshot",
            "updated_at",
        ]
    )

    rules_snapshot = []
    for item in invoice.items.select_related("gst_rule_version__configuration").all():
        rule = item.gst_rule_version
        rules_snapshot.append(
            {
                "invoice_item_id": item.id,
                "tax_adjustment_for": item.tax_adjustment_for_id,
                "tax_adjustment_base": str(item.tax_adjustment_base),
                "description": item.description,
                "sac_code": item.sac_code,
                "gst_rate": str(item.gst_rate),
                "cgst_rate": str(item.cgst_rate),
                "sgst_rate": str(item.sgst_rate),
                "igst_rate": str(item.igst_rate),
                "itc_eligible": item.itc_eligible,
                "gst_rule_version_id": rule.id if rule else None,
                "rule_effective_from": str(rule.effective_from) if rule else None,
                "rule_legal_reference": rule.legal_reference if rule else "",
            }
        )

    InvoiceTaxSnapshot.objects.create(
        invoice=invoice,
        business_gstin=profile.gstin if profile else "27ADGFS3125H1Z4",
        business_state_code=profile.state_code if profile else "27",
        customer_gstin=invoice.customer.gstin or "",
        place_of_supply_state_code=invoice.place_of_supply_state_code,
        supply_type=invoice.supply_type,
        rules_snapshot=rules_snapshot,
    )

    log_audit_event(
        user=user,
        action="APPROVE",
        model_name="Invoice",
        object_id=invoice.id,
        object_repr=str(invoice),
        changes={"invoice_number": invoice.invoice_number, "grand_total": str(invoice.grand_total)},
    )
    return invoice


@transaction.atomic
def cancel_invoice(invoice: Invoice, user, reason: str) -> Invoice:
    if invoice.status in (InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED):
        raise ValidationError(f"Cannot cancel invoice in '{invoice.status}' status.")
    if invoice.items.filter(tax_adjustments__isnull=False).exclude(
        tax_adjustments__invoice__status=InvoiceStatus.CANCELLED
    ).exists():
        raise ValidationError("Cancel linked GST adjustment notes before cancelling this invoice.")
    if invoice.paid_amount > 0:
        raise ValidationError(
            "Invoice has recorded payments. Issue a Credit Note and refund instead of cancelling."
        )

    prev = invoice.status
    invoice.status = InvoiceStatus.CANCELLED
    invoice.cancellation_reason = reason
    invoice.cancelled_at = timezone.now()
    invoice.save(update_fields=["status", "cancellation_reason", "cancelled_at", "updated_at"])

    log_audit_event(
        user=user,
        action="CANCEL",
        model_name="Invoice",
        object_id=invoice.id,
        object_repr=str(invoice),
        changes={"from": prev, "to": InvoiceStatus.CANCELLED, "reason": reason},
    )
    return invoice


@transaction.atomic
def duplicate_invoice_as_draft(source: Invoice, user) -> Invoice:
    fy = FinancialYear.objects.filter(is_active=True).first() or source.financial_year
    dup = Invoice.objects.create(
        draft_reference=generate_draft_reference(),
        invoice_type=InvoiceType.TAX_INVOICE,
        financial_year=fy,
        customer=source.customer,
        booking=source.booking,
        status=InvoiceStatus.DRAFT,
        invoice_date=timezone.localdate(),
        place_of_supply_override=source.place_of_supply_override,
        place_of_supply_state=source.place_of_supply_state,
        place_of_supply_state_code=source.place_of_supply_state_code,
        supply_type=source.supply_type,
        notes=source.notes,
        terms_and_conditions=source.terms_and_conditions,
        created_by=user,
    )
    for item in source.items.all():
        InvoiceItem.objects.create(
            invoice=dup,
            service=item.service,
            gst_rule_version=item.gst_rule_version,
            description=item.description,
            sac_code=item.sac_code,
            quantity=item.quantity,
            unit_price=item.unit_price,
            discount_amount=item.discount_amount,
            is_tax_inclusive=item.is_tax_inclusive,
            taxable_value=item.taxable_value,
            gst_rate=item.gst_rate,
            cgst_rate=item.cgst_rate,
            cgst_amount=item.cgst_amount,
            sgst_rate=item.sgst_rate,
            sgst_amount=item.sgst_amount,
            igst_rate=item.igst_rate,
            igst_amount=item.igst_amount,
            line_total=item.line_total,
            itc_eligible=item.itc_eligible,
        )
    return recalculate_invoice_totals(dup)
