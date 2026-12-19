from datetime import date
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from apps.billing.models import Invoice
from apps.catalog.models import ServiceCategory
from apps.core.models import BusinessProfile, BusinessSettings, FinancialYear
from apps.customers.models import Customer
from apps.gst.models import GSTConfiguration, GSTRuleVersion, PlaceOfSupplyRule, RuleApprovalStatus

User = get_user_model()


@pytest.mark.django_db
def test_seed_gst_categories_and_comprehensive_billing_scenarios():
    # 1. Seed 13 categories
    call_command("seed_gst_categories")
    assert GSTConfiguration.objects.count() >= 13

    # Approve Cottage <= 7500 (5%), Cottage > 7500 (18%), Restaurant (5%), Hall (18%), Event Management (18%)
    admin_role, _ = Role.objects.get_or_create(code=RoleCode.ADMIN, defaults={"name": "Admin"})
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    admin = User.objects.create_user(email="gstadmin@eknath.in", username="gstadmin@eknath.in", password="Password123!", role=admin_role)
    staff = User.objects.create_user(email="gststaff@eknath.in", username="gststaff@eknath.in", password="Password123!", role=staff_role)

    for code in ("COTTAGE_UPTO_7500", "COTTAGE_ABOVE_7500", "RESTAURANT_FOOD", "HALL_BOOKING", "EVENT_MANAGEMENT"):
        rule = GSTRuleVersion.objects.get(configuration__code=code)
        rule.approval_status = RuleApprovalStatus.APPROVED
        rule.verified_by_ca = True
        rule.save()

    profile = BusinessProfile.objects.create(business_name="Eknath Agro Tourism", state_code="27")
    BusinessSettings.objects.create(business_profile=profile, invoice_prefix="EAT", invoice_number_padding=4)
    FinancialYear.objects.create(code="2026-27", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31), is_active=True)

    cottage_5_cat = ServiceCategory.objects.get(code="COTTAGE_UPTO_7500")
    cottage_18_cat = ServiceCategory.objects.get(code="COTTAGE_ABOVE_7500")
    food_cat = ServiceCategory.objects.get(code="RESTAURANT_FOOD")
    hall_cat = ServiceCategory.objects.get(code="HALL_BOOKING")
    event_cat = ServiceCategory.objects.get(code="EVENT_MANAGEMENT")

    client = APIClient()

    # Unauthorized GST config update & invalid GST rate
    client.force_authenticate(user=staff)
    assert (
        client.post(
            reverse("gst-category-list"),
            {"name": "Illegal", "code": "ILL"},
            format="json",
        ).status_code
        == status.HTTP_403_FORBIDDEN
    )

    client.force_authenticate(user=admin)
    assert (
        client.post(
            reverse("gst-rule-version-list"),
            {
                "configuration": GSTConfiguration.objects.first().id,
                "version_number": 99,
                "gst_rate": "150.00",
                "cgst_rate": "75.00",
                "sgst_rate": "75.00",
                "igst_rate": "150.00",
                "effective_from": "2026-04-01",
            },
            format="json",
        ).status_code
        == status.HTTP_400_BAD_REQUEST
    )

    # Batch calculate endpoint: Cottage 5000 (5%), Food 2000 (5%), Hall 10000 (18%)
    calc_res = client.post(
        reverse("gst-calculate"),
        {
            "customer_state_code": "27",
            "items": [
                {"service_category": cottage_5_cat.id, "quantity": "1.00", "unit_price": "5000.00"},
                {"service_category": food_cat.id, "quantity": "1.00", "unit_price": "2000.00"},
                {"service_category": hall_cat.id, "quantity": "1.00", "unit_price": "10000.00"},
            ],
        },
        format="json",
    )
    assert calc_res.status_code == status.HTTP_200_OK
    assert Decimal(calc_res.data["lines"][0]["taxable_value"]) == Decimal("4761.90")
    assert Decimal(calc_res.data["lines"][0]["cgst_amount"]) == Decimal("119.05")
    assert Decimal(calc_res.data["lines"][0]["sgst_amount"]) == Decimal("119.05")
    assert Decimal(calc_res.data["lines"][0]["line_total"]) == Decimal("5000.00")
    assert calc_res.data["lines"][0]["itc_warning_message"] != ""
    assert Decimal(calc_res.data["lines"][2]["taxable_value"]) == Decimal("8474.58")
    assert Decimal(calc_res.data["lines"][2]["cgst_amount"]) == Decimal("762.71")
    assert Decimal(calc_res.data["lines"][2]["sgst_amount"]) == Decimal("762.71")
    assert Decimal(calc_res.data["lines"][2]["line_total"]) == Decimal("10000.00")
    assert Decimal(calc_res.data["summary"]["grand_total"]) == Decimal("17000.00")

    # Accommodation at 7500 vs above 7500
    thresh_res = client.post(
        reverse("gst-calculate"),
        {
            "customer_state_code": "27",
            "items": [
                {"service_category": cottage_5_cat.id, "quantity": "1.00", "unit_price": "7500.00"},
                {"service_category": cottage_18_cat.id, "quantity": "1.00", "unit_price": "8000.00"},
            ],
        },
        format="json",
    )
    assert Decimal(thresh_res.data["lines"][0]["gst_rate"]) == Decimal("5.00")
    assert Decimal(thresh_res.data["lines"][1]["gst_rate"]) == Decimal("18.00")

    # Interstate IGST for Event Management B2B (Karnataka GSTIN)
    ka_cust = Customer.objects.create(
        name="Bangalore Corp",
        mobile="9876543288",
        state="Karnataka",
        state_code="29",
        gstin="29ABCDE1234F1Z5",
        customer_type="BUSINESS",
    )
    inv_res = client.post(
        reverse("invoice-list"),
        {
            "customer": ka_cust.id,
            "place_of_supply_state_code": "29",
            "items": [
                {
                    "service_category": event_cat.id,
                    "place_of_supply_rule": PlaceOfSupplyRule.RECIPIENT_LOCATION,
                    "description": "Corporate Event",
                    "quantity": "1.00",
                    "unit_price": "10000.00",
                    "discount_amount": "1000.00",
                }
            ],
        },
        format="json",
    )
    assert inv_res.status_code == status.HTTP_201_CREATED
    assert Decimal(inv_res.data["taxable_amount"]) == Decimal("7627.12")
    assert Decimal(inv_res.data["igst_amount"]) == Decimal("1372.88")
    assert Decimal(inv_res.data["grand_total"]) == Decimal("9000.00")

    # Issue invoice -> historical invoice unaffected by future GST rate change
    inv_id = inv_res.data["id"]
    issue_res = client.post(reverse("invoice-issue", args=[inv_id]))
    assert issue_res.status_code == status.HTTP_200_OK
    inv_num = issue_res.data["invoice_number"]

    # Retire old event rule & approve new 28% rule -> historical invoice stays 18%
    old_rule = GSTRuleVersion.objects.get(configuration__code="EVENT_MANAGEMENT")
    old_rule.approval_status = RuleApprovalStatus.RETIRED
    old_rule.save()
    GSTRuleVersion.objects.create(
        configuration=old_rule.configuration,
        version_number=2,
        gst_rate=Decimal("28.00"),
        cgst_rate=Decimal("14.00"),
        sgst_rate=Decimal("14.00"),
        igst_rate=Decimal("28.00"),
        effective_from=date(2026, 4, 1),
        approval_status=RuleApprovalStatus.APPROVED,
        verified_by_ca=True,
    )
    hist_inv = Invoice.objects.get(pk=inv_id)
    assert hist_inv.igst_amount == Decimal("1372.88")
    assert hist_inv.invoice_number == inv_num
    assert client.get(reverse("invoice-pdf", args=[inv_id])).content.startswith(b"%PDF-")
