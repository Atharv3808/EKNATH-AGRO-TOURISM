"""Apply missing GST through a linked, tax-only debit note."""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from apps.core.audit import log_audit_event
from apps.core.models import BusinessProfile, FinancialYear
from apps.core.states import GST_STATES
from apps.gst.engine import calculate_line_gst, find_applicable_approved_rule
from apps.gst.models import GSTConfiguration, SupplyClassification
from .models import Invoice, InvoiceItem, InvoiceStatus, InvoiceType
from .services import generate_draft_reference, issue_invoice


class TaxAdjustmentInput(serializers.Serializer):
    place_of_supply_state_code = serializers.ChoiceField(choices=list(GST_STATES))
    lines = serializers.DictField(child=serializers.IntegerField(min_value=1), allow_empty=False)

    def validate_lines(self, value):
        if any(not key.isdigit() for key in value):
            raise serializers.ValidationError("Use invoice item IDs as keys.")
        return value


def eligible_items(invoice):
    adjusted = InvoiceItem.objects.filter(
        tax_adjustment_for__invoice=invoice,
    ).exclude(invoice__status=InvoiceStatus.CANCELLED).values("tax_adjustment_for_id")
    return invoice.items.filter(
        taxable_value__gt=0, gst_rate=0, cgst_amount=0, sgst_amount=0,
        igst_amount=0, is_tax_inclusive=False, tax_adjustment_for__isnull=True,
    ).exclude(id__in=adjusted)


def adjustment_options(invoice, pos_code):
    if invoice.invoice_type != InvoiceType.TAX_INVOICE or invoice.status not in (
        InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.PAID,
    ):
        raise ValidationError("Only issued tax invoices can receive a GST adjustment.")
    if pos_code not in GST_STATES:
        raise ValidationError({"place_of_supply_state_code": "Select a valid place of supply."})

    snapshot = getattr(invoice, "tax_snapshot", None)
    profile = BusinessProfile.objects.filter(is_active=True).first()
    business_code = snapshot.business_state_code if snapshot else profile.state_code if profile else None
    if not business_code:
        raise ValidationError("Configure the business state before applying GST.")

    configs = GSTConfiguration.objects.filter(is_active=True).exclude(
        supply_classification__in=[SupplyClassification.EXEMPT, SupplyClassification.NIL_RATED, SupplyClassification.ZERO_RATED],
    )
    configs = list(configs)
    result = []
    for item in eligible_items(invoice).select_related("service"):
        options = []
        for config in configs:
            rule = find_applicable_approved_rule(
                configuration=config, unit_price=item.unit_price, as_of_date=invoice.invoice_date,
            )
            if not rule or rule.gst_rate <= 0:
                continue
            calc = calculate_line_gst(
                quantity=Decimal("1"), unit_price=item.taxable_value,
                is_tax_inclusive=False,
                business_state_code=business_code, customer_state_code=invoice.customer.state_code,
                explicit_place_of_supply=pos_code, rule_version=rule,
            )
            if calc.total_tax <= 0:
                continue
            cat_match = bool(
                (item.service_category_id and config.service_category_id == item.service_category_id)
                or (item.service_id and config.service_category_id == item.service.category_id)
            )
            sac_match = bool(item.sac_code and config.sac_code == item.sac_code)
            options.append({
                "rule_id": rule.id, "name": config.name, "sac_code": config.sac_code,
                "gst_rate": str(calc.gst_rate), "cgst_amount": str(calc.cgst_amount),
                "sgst_amount": str(calc.sgst_amount), "igst_amount": str(calc.igst_amount),
                "total_tax": str(calc.total_tax), "supply_type": calc.supply_type,
                "cgst_rate": str(calc.cgst_rate), "sgst_rate": str(calc.sgst_rate),
                "igst_rate": str(calc.igst_rate),
                "matches": cat_match or sac_match,
                "_cat_match": cat_match,
            })
        cat_matches = [o["rule_id"] for o in options if o["_cat_match"]]
        matches = cat_matches if cat_matches else [o["rule_id"] for o in options if o["matches"]]
        for o in options:
            o.pop("_cat_match", None)
        result.append({
            "item_id": item.id, "description": item.description,
            "taxable_value": str(item.taxable_value), "options": options,
            "suggested_rule_id": matches[0] if len(matches) == 1 else None,
        })
    return result


@transaction.atomic
def apply_tax_adjustment(invoice_id, user, pos_code, selections):
    invoice = Invoice.objects.select_for_update().select_related("customer").get(pk=invoice_id)
    options = {str(row["item_id"]): row for row in adjustment_options(invoice, pos_code)}
    selected = []
    for item_id, rule_id in selections.items():
        row = options.get(item_id)
        option = next((o for o in row["options"] if o["rule_id"] == rule_id), None) if row else None
        if not option:
            raise ValidationError({"lines": "A selected line or rule is no longer eligible. Refresh the preview."})
        selected.append((item_id, option))
    if not selected:
        raise ValidationError({"lines": "Select at least one line."})

    today = timezone.localdate()
    fy = FinancialYear.objects.filter(is_active=True, start_date__lte=today, end_date__gte=today).first()
    if not fy:
        raise ValidationError("Configure the active financial year for the debit note date.")
    note = Invoice.objects.create(
        draft_reference=generate_draft_reference(), invoice_type=InvoiceType.DEBIT_NOTE,
        parent_invoice=invoice, financial_year=fy, customer=invoice.customer,
        invoice_date=today, created_by=user, place_of_supply_override=pos_code,
        place_of_supply_state_code=pos_code, place_of_supply_state=GST_STATES[pos_code],
        supply_type=selected[0][1]["supply_type"],
        notes=f"GST adjustment for {invoice.invoice_number}",
    )
    for item_id, option in selected:
        original = invoice.items.get(pk=item_id)
        InvoiceItem.objects.create(
            invoice=note, tax_adjustment_for=original, tax_adjustment_base=original.taxable_value,
            service=original.service, service_category=original.service_category,
            gst_rule_version_id=option["rule_id"], sac_code=option["sac_code"],
            description=f"GST adjustment: {original.description}"[:255],
            quantity=1, unit_price=0, taxable_value=0, gst_rate=Decimal(option["gst_rate"]),
            cgst_rate=Decimal(option["cgst_rate"]), sgst_rate=Decimal(option["sgst_rate"]),
            igst_rate=Decimal(option["igst_rate"]),
            cgst_amount=Decimal(option["cgst_amount"]), sgst_amount=Decimal(option["sgst_amount"]),
            igst_amount=Decimal(option["igst_amount"]), line_total=Decimal(option["total_tax"]),
        )
    note = issue_invoice(note, user)
    log_audit_event(user=user, action="CREATE", model_name="GSTAdjustment", object_id=note.id,
        object_repr=str(note), changes={"original_invoice": invoice.invoice_number, "lines": selections})
    return note
