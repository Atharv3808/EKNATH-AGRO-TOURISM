"""Shared booking invoice calculation for preview and conversion."""
from decimal import Decimal

from rest_framework.exceptions import ValidationError

from apps.gst.billing_rules import needs_confirmation, validate_billing_rule
from apps.gst.engine import calculate_line_gst, find_applicable_approved_rule, round_currency, round_invoice_total
from apps.gst.models import GSTConfiguration


def booking_item_service(item):
    # Older bookings may have a resource without a copied service link.
    return item.service or (item.resource.service if item.resource_id else None)


def calculate_booking_lines(booking, items, business_state_code, invoice_date, *, actor=None, confirmations=None, preview=False):
    lines = []
    for item in items:
        service = booking_item_service(item)
        if item.resource_id and item.resource.service_id and service and service.id != item.resource.service_id:
            raise ValidationError({"items": "The booking service differs from the resource's linked service. Review the booking before billing."})
        category_id = service.category_id if service else None
        sac = service.sac_code if service else ""
        rule = find_applicable_approved_rule(
            service_category_id=category_id, sac_code=sac,
            unit_price=item.unit_price, as_of_date=invoice_date,
        )
        if not preview:
            validate_billing_rule(rule, category_id=category_id, actor=actor,
                reason=(confirmations or {}).get(str(item.id), ""))
        calc = calculate_line_gst(
            quantity=item.quantity, unit_price=item.unit_price,
            discount_amount=item.discount_amount,
            gst_rate=None,
            is_tax_inclusive=True,
            business_state_code=business_state_code,
            customer_state_code=booking.customer.state_code,
            customer_gstin=booking.customer.gstin or "",
            sac_code=sac, rule_version=rule,
        )
        lines.append((item, rule, calc))
    if len({calc.place_of_supply_state_code for _, _, calc in lines}) > 1:
        raise ValidationError({"items": "Items have different places of supply. Bill them separately."})
    return lines


def serialize_booking_lines(lines):
    result = []
    configurations = {}
    totals = dict.fromkeys(
        ("subtotal_amount", "discount_amount", "taxable_amount", "cgst_amount", "sgst_amount", "igst_amount", "grand_total"),
        Decimal("0.00"),
    )
    for item, rule, calc in lines:
        service = booking_item_service(item)
        if service and not rule and service.category_id not in configurations:
            configurations[service.category_id] = GSTConfiguration.objects.filter(
                service_category_id=service.category_id, is_active=True
            ).order_by("id").first()
        config = configurations.get(service.category_id) if service and not rule else None
        result.append({
            "booking_item": item.id, "service": service.id if service else None,
            "item_code": service.code if service else "",
            "service_name": service.name if service else item.description,
            "gst_category_code": calc.gst_category_code,
            "gst_category_name": calc.gst_category_name,
            "is_tax_inclusive": True,
            "inclusive_amount": str(calc.inclusive_amount),
            "description": item.description, "sac_code": calc.sac_code,
            "quantity": str(item.quantity), "unit_price": str(item.unit_price),
            "discount_amount": str(item.discount_amount), "gst_rate": str(calc.gst_rate) if rule else None,
            "cgst_rate": str(calc.cgst_rate) if rule else None,
            "sgst_rate": str(calc.sgst_rate) if rule else None,
            "igst_rate": str(calc.igst_rate) if rule else None,
            "taxable_value": str(calc.taxable_value), "cgst_amount": str(calc.cgst_amount) if rule else None,
            "sgst_amount": str(calc.sgst_amount) if rule else None, "igst_amount": str(calc.igst_amount) if rule else None,
            "total_tax": str(calc.total_tax) if rule else None,
            "line_total": str(calc.line_total) if rule else None, "requires_supply_confirmation": needs_confirmation(rule),
            "gst_rule_missing": not bool(rule),
            "gst_configuration_id": config.id if config else None,
        })
        totals["subtotal_amount"] += round_currency(item.quantity * item.unit_price)
        totals["discount_amount"] += item.discount_amount
        totals["taxable_amount"] += calc.taxable_value
        totals["cgst_amount"] += calc.cgst_amount
        totals["sgst_amount"] += calc.sgst_amount
        totals["igst_amount"] += calc.igst_amount
        totals["grand_total"] += calc.line_total
    totals["total_tax"] = totals["cgst_amount"] + totals["sgst_amount"] + totals["igst_amount"]
    total = totals["grand_total"].quantize(Decimal("1"), rounding="ROUND_HALF_UP")
    totals["round_off_amount"] = total - totals["grand_total"]
    totals["grand_total"] = total
    return result, {key: str(value) for key, value in totals.items()}
