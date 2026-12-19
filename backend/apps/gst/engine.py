from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from django.db.models import Q
from django.utils import timezone

from .models import (
    GSTConfiguration,
    GSTRuleVersion,
    PlaceOfSupplyRule,
    RuleApprovalStatus,
    SupplyClassification,
)

TWO_PLACES = Decimal("0.01")
HUNDRED = Decimal("100.00")


def round_currency(value: Decimal) -> Decimal:
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def round_invoice_total(value: Decimal) -> tuple[Decimal, Decimal]:
    """Return the payable whole-rupee total and its round-off adjustment."""
    total = Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP).quantize(TWO_PLACES)
    return total, round_currency(total - value)


@dataclass(frozen=True)
class GSTLineResult:
    taxable_value: Decimal
    gst_rate: Decimal
    cgst_rate: Decimal
    cgst_amount: Decimal
    sgst_rate: Decimal
    sgst_amount: Decimal
    igst_rate: Decimal
    igst_amount: Decimal
    total_tax: Decimal
    line_total: Decimal
    supply_type: str  # INTRA_STATE | INTER_STATE
    place_of_supply_state_code: str
    itc_eligible: bool
    itc_warning_message: str
    rule_version_id: int | None
    sac_code: str
    supply_classification: str
    is_tax_inclusive: bool = True
    inclusive_amount: Decimal = Decimal("0.00")
    gst_category_code: str = ""
    gst_category_name: str = ""


def resolve_place_of_supply(
    *,
    business_state_code: str,
    customer_state_code: str,
    customer_gstin: str = "",
    place_of_supply_rule: str = PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
    explicit_place_of_supply: str | None = None,
) -> tuple[str, str]:
    """
    Determine Place of Supply state code and supply_type (INTRA_STATE vs INTER_STATE).
    Never relies solely on customer GSTIN prefix; uses IGST Section 12 rules.
    """
    if explicit_place_of_supply:
        pos_code = explicit_place_of_supply.strip()
    elif place_of_supply_rule == PlaceOfSupplyRule.RECIPIENT_LOCATION and customer_gstin:
        pos_code = customer_state_code.strip() or business_state_code
    else:
        pos_code = business_state_code

    supply_type = "INTRA_STATE" if pos_code == business_state_code else "INTER_STATE"
    return pos_code, supply_type


def find_applicable_approved_rule(
    *,
    configuration: GSTConfiguration | None = None,
    service_category_id: int | None = None,
    sac_code: str = "",
    unit_price: Decimal = Decimal("0.00"),
    as_of_date: date | None = None,
) -> GSTRuleVersion | None:
    """
    Look up the latest APPROVED GSTRuleVersion effective on `as_of_date`
    matching unit_rate_threshold_min/max if configured.
    """
    target_date = as_of_date or timezone.localdate()
    qs = GSTRuleVersion.objects.select_related("configuration").filter(
        approval_status=RuleApprovalStatus.APPROVED,
        configuration__is_active=True,
        effective_from__lte=target_date,
    ).filter(Q(effective_until__isnull=True) | Q(effective_until__gte=target_date))

    if configuration is not None:
        qs = qs.filter(configuration=configuration)
    elif service_category_id is not None:
        qs = qs.filter(configuration__service_category_id=service_category_id)
    elif sac_code:
        qs = qs.filter(configuration__sac_code=sac_code)
    else:
        return None

    for rule in qs.order_by("-effective_from", "-version_number"):
        if rule.unit_rate_threshold_min is not None and unit_price < rule.unit_rate_threshold_min:
            continue
        if rule.unit_rate_threshold_max is not None and unit_price > rule.unit_rate_threshold_max:
            continue
        return rule

    # Only explicitly grouped slabs may substitute for the selected category.
    if service_category_id is not None and configuration is None:
        groups = list(GSTConfiguration.objects.filter(
            service_category_id=service_category_id, is_active=True
        ).exclude(rate_group="").values_list("rate_group", flat=True).distinct())
        if len(groups) == 1:
            siblings = GSTRuleVersion.objects.select_related("configuration").filter(
                configuration__rate_group=groups[0], configuration__is_active=True,
                approval_status=RuleApprovalStatus.APPROVED, effective_from__lte=target_date,
            ).filter(Q(effective_until__isnull=True) | Q(effective_until__gte=target_date))
            for rule in siblings.order_by("-effective_from", "-version_number"):
                if rule.unit_rate_threshold_min is not None and unit_price < rule.unit_rate_threshold_min:
                    continue
                if rule.unit_rate_threshold_max is not None and unit_price > rule.unit_rate_threshold_max:
                    continue
                return rule

    return None


def calculate_line_gst(
    *,
    quantity: Decimal,
    unit_price: Decimal,
    discount_amount: Decimal = Decimal("0.00"),
    gst_rate: Decimal | None = None,
    is_tax_inclusive: bool = True,
    business_state_code: str = "27",
    customer_state_code: str = "27",
    customer_gstin: str = "",
    explicit_place_of_supply: str | None = None,
    place_of_supply_rule: str = PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
    supply_classification: str = SupplyClassification.TAXABLE,
    sac_code: str = "",
    itc_eligible: bool = False,
    rule_version: GSTRuleVersion | None = None,
) -> GSTLineResult:
    """
    Pure, deterministic Decimal GST calculation for a single invoice line.
    Defaults to GST-inclusive pricing: configured prices already include GST,
    and taxable value + CGST + SGST/IGST always equal the inclusive amount exactly.
    """
    qty = Decimal(quantity)
    price = Decimal(unit_price)
    discount = Decimal(discount_amount)

    effective_classification = (
        rule_version.configuration.supply_classification
        if rule_version
        else supply_classification
    )
    effective_pos_rule = (
        rule_version.configuration.place_of_supply_rule
        if rule_version
        else place_of_supply_rule
    )
    effective_sac = (
        rule_version.configuration.sac_code if rule_version else sac_code
    )
    effective_itc = rule_version.itc_eligible if rule_version else itc_eligible
    gst_category_code = rule_version.configuration.code if rule_version else ""
    gst_category_name = rule_version.configuration.name if rule_version else ""

    pos_code, supply_type = resolve_place_of_supply(
        business_state_code=business_state_code,
        customer_state_code=customer_state_code,
        customer_gstin=customer_gstin,
        place_of_supply_rule=effective_pos_rule,
        explicit_place_of_supply=explicit_place_of_supply,
    )

    if effective_classification in (
        SupplyClassification.EXEMPT,
        SupplyClassification.NIL_RATED,
        SupplyClassification.ZERO_RATED,
    ):
        resolved_rate = Decimal("0.00")
    elif gst_rate is not None:
        resolved_rate = Decimal(gst_rate)
    elif rule_version is not None:
        resolved_rate = Decimal(rule_version.gst_rate)
    else:
        resolved_rate = Decimal("0.00")

    gross_after_discount = max(Decimal("0.00"), round_currency((qty * price) - discount))

    if is_tax_inclusive and resolved_rate > 0:
        divisor = Decimal("1.00") + (resolved_rate / HUNDRED)
        taxable_value = round_currency(gross_after_discount / divisor)
        total_tax = round_currency(gross_after_discount - taxable_value)
    else:
        taxable_value = gross_after_discount
        total_tax = round_currency(taxable_value * (resolved_rate / HUNDRED))

    if resolved_rate == 0:
        cgst_rate = sgst_rate = igst_rate = Decimal("0.00")
        cgst_amount = sgst_amount = igst_amount = Decimal("0.00")
    elif supply_type == "INTRA_STATE":
        if rule_version is not None and gst_rate is None:
            cgst_rate = Decimal(rule_version.cgst_rate)
            sgst_rate = Decimal(rule_version.sgst_rate)
        else:
            cgst_rate = (resolved_rate / Decimal("2")).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            sgst_rate = resolved_rate - cgst_rate
        igst_rate = Decimal("0.00")

        # Split extracted/computed total_tax exactly so CGST + SGST == total_tax
        # and taxable_value + CGST + SGST == gross_after_discount for inclusive prices.
        cgst_amount = round_currency(total_tax / Decimal("2"))
        sgst_amount = round_currency(total_tax - cgst_amount)
        igst_amount = Decimal("0.00")
    else:
        cgst_rate = sgst_rate = Decimal("0.00")
        igst_rate = resolved_rate
        cgst_amount = sgst_amount = Decimal("0.00")
        igst_amount = total_tax

    line_total = round_currency(taxable_value + cgst_amount + sgst_amount + igst_amount)
    total_tax_amt = round_currency(cgst_amount + sgst_amount + igst_amount)
    warning_msg = (
        rule_version.itc_warning_message
        if (rule_version and not effective_itc)
        else (
            ""
            if effective_itc
            else "Input Tax Credit (ITC) is not available under this applicable tax scheme. Verify eligibility before claiming ITC."
        )
    )

    return GSTLineResult(
        taxable_value=taxable_value,
        gst_rate=resolved_rate,
        cgst_rate=cgst_rate,
        cgst_amount=cgst_amount,
        sgst_rate=sgst_rate,
        sgst_amount=sgst_amount,
        igst_rate=igst_rate,
        igst_amount=igst_amount,
        total_tax=total_tax_amt,
        line_total=line_total,
        supply_type=supply_type,
        place_of_supply_state_code=pos_code,
        itc_eligible=effective_itc,
        itc_warning_message=warning_msg,
        rule_version_id=rule_version.id if rule_version else None,
        sac_code=effective_sac,
        supply_classification=effective_classification,
        is_tax_inclusive=is_tax_inclusive,
        inclusive_amount=gross_after_discount if is_tax_inclusive else line_total,
        gst_category_code=gst_category_code,
        gst_category_name=gst_category_name,
    )


def calculate_service_gst(
    *,
    service,
    quantity: Decimal = Decimal("1.00"),
    unit_price: Decimal | None = None,
    discount_amount: Decimal = Decimal("0.00"),
    business_state_code: str = "27",
    customer_state_code: str = "27",
    customer_gstin: str = "",
    explicit_place_of_supply: str | None = None,
    as_of_date: date | None = None,
    is_tax_inclusive: bool = True,
) -> tuple[GSTRuleVersion | None, GSTLineResult]:
    """
    Centralized service -> GST rule -> GST-inclusive breakdown lookup.
    """
    effective_price = Decimal(unit_price) if unit_price is not None else Decimal(service.base_price)
    rule = find_applicable_approved_rule(
        service_category_id=service.category_id,
        sac_code=service.sac_code,
        unit_price=effective_price,
        as_of_date=as_of_date,
    )
    calc = calculate_line_gst(
        quantity=quantity,
        unit_price=effective_price,
        discount_amount=discount_amount,
        gst_rate=None,
        is_tax_inclusive=is_tax_inclusive,
        business_state_code=business_state_code,
        customer_state_code=customer_state_code,
        customer_gstin=customer_gstin,
        explicit_place_of_supply=explicit_place_of_supply,
        sac_code=service.sac_code,
        itc_eligible=service.itc_eligible,
        rule_version=rule,
    )
    return rule, calc
