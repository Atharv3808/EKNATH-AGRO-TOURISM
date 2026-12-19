from decimal import Decimal

import pytest
from django.utils import timezone

from apps.gst.engine import calculate_line_gst, find_applicable_approved_rule
from apps.gst.models import GSTConfiguration


@pytest.mark.django_db
@pytest.mark.parametrize(("code", "price", "total", "central", "state"), [
    ("COTTAGE_UPTO_7500", "7500", "5", "2.5", "2.5"),
    ("COTTAGE_ABOVE_7500", "7500.01", "18", "9", "9"),
    ("RESTAURANT_FOOD", "2000", "5", "2.5", "2.5"),
    ("OUTDOOR_CATERING", "2000", "5", "2.5", "2.5"),
    ("HALL_BOOKING", "10000", "18", "9", "9"),
    ("HALL_CATERING_PKG", "10000", "5", "2.5", "2.5"),
    ("EVENT_MANAGEMENT", "10000", "18", "9", "9"),
    ("DECORATION_SERVICES", "10000", "18", "9", "9"),
    ("ENTERTAINMENT_ACTIVITIES", "10000", "18", "9", "9"),
])
def test_supplied_master_rates(code, price, total, central, state):
    config = GSTConfiguration.objects.get(code=code)
    rule = find_applicable_approved_rule(configuration=config, unit_price=Decimal(price), as_of_date=timezone.localdate())
    assert rule is not None
    assert (rule.gst_rate, rule.cgst_rate, rule.sgst_rate) == tuple(map(Decimal, (total, central, state)))


@pytest.mark.django_db
@pytest.mark.parametrize(("category", "price", "taxable", "cgst", "sgst", "total"), [
    ("COTTAGE_UPTO_7500", "5000", "4761.90", "119.05", "119.05", "5000.00"),
    ("HALL_BOOKING", "10000", "8474.58", "762.71", "762.71", "10000.00"),
    ("COTTAGE_UPTO_7500", "7500", "7142.86", "178.57", "178.57", "7500.00"),
    ("COTTAGE_ABOVE_7500", "7500.01", "6355.94", "572.04", "572.03", "7500.01"),
    ("RESTAURANT_FOOD", "1000", "952.38", "23.81", "23.81", "1000.00"),
    ("OUTDOOR_CATERING", "2000", "1904.76", "47.62", "47.62", "2000.00"),
    ("HALL_CATERING_PKG", "10000", "9523.81", "238.10", "238.09", "10000.00"),
    ("EVENT_MANAGEMENT", "10000", "8474.58", "762.71", "762.71", "10000.00"),
    ("DECORATION_SERVICES", "10000", "8474.58", "762.71", "762.71", "10000.00"),
])
def test_required_billing_examples(category, price, taxable, cgst, sgst, total):
    config = GSTConfiguration.objects.get(code=category)
    rule = find_applicable_approved_rule(configuration=config, unit_price=Decimal(price), as_of_date=timezone.localdate())
    assert rule is not None
    result = calculate_line_gst(quantity=Decimal("1"), unit_price=Decimal(price), rule_version=rule,
        business_state_code="27", customer_state_code="27", is_tax_inclusive=True)
    assert result.taxable_value == Decimal(taxable)
    assert result.cgst_amount == Decimal(cgst)
    assert result.sgst_amount == Decimal(sgst)
    assert result.line_total == Decimal(total)
    assert result.taxable_value + result.cgst_amount + result.sgst_amount == Decimal(price)


@pytest.mark.django_db
@pytest.mark.parametrize("rate", ["5.00", "18.00", "12.00", "28.00"])
@pytest.mark.parametrize("amount", ["1.00", "99.00", "333.33", "1234.56", "4500.00", "5000.00", "7500.00", "7500.01", "10000.00", "35000.00"])
def test_gst_inclusive_rounding_always_exact(rate, amount):
    res = calculate_line_gst(
        quantity=Decimal("1"),
        unit_price=Decimal(amount),
        gst_rate=Decimal(rate),
        is_tax_inclusive=True,
        business_state_code="27",
        customer_state_code="27",
    )
    assert res.taxable_value + res.cgst_amount + res.sgst_amount + res.igst_amount == Decimal(amount)
    assert res.line_total == Decimal(amount)
