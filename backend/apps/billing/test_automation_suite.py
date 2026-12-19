from datetime import date
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode, User
from apps.billing.models import Invoice, InvoiceItem, PriceAuditLog
from apps.catalog.models import Service, ServiceCategory
from apps.core.models import BusinessProfile, FinancialYear
from apps.customers.models import Customer
from apps.gst.models import GSTConfiguration, GSTRuleVersion, RuleApprovalStatus


@pytest.mark.django_db
def test_gst_automation_dynamic_pricing_calendar_reports_and_security():
    call_command("seed_defaults")
    call_command("seed_gst_categories")
    # Test fixtures explicitly simulate reviewed rules; production seeding never approves them.
    GSTRuleVersion.objects.update(approval_status=RuleApprovalStatus.APPROVED, verified_by_ca=True)
    call_command("seed_catalog")

    admin_role, _ = Role.objects.get_or_create(code=RoleCode.ADMIN, defaults={"name": "Admin"})
    mgr_role, _ = Role.objects.get_or_create(code=RoleCode.MANAGER, defaults={"name": "Manager"})
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    acc_role, _ = Role.objects.get_or_create(code=RoleCode.ACCOUNTANT, defaults={"name": "Accountant"})

    admin = User.objects.create_user(email="auto_admin@eknath.in", username="auto_admin", password="Password123!", role=admin_role)
    manager = User.objects.create_user(email="auto_mgr@eknath.in", username="auto_mgr", password="Password123!", role=mgr_role)
    staff = User.objects.create_user(email="auto_staff@eknath.in", username="auto_staff", password="Password123!", role=staff_role)
    accountant = User.objects.create_user(email="auto_acc@eknath.in", username="auto_acc", password="Password123!", role=acc_role)

    cust_intra = Customer.objects.create(name="Ramesh Patil", mobile="9876500001", state="Maharashtra", state_code="27")
    cust_inter = Customer.objects.create(name="Anil Sharma", mobile="9876500002", state="Karnataka", state_code="29")

    client = APIClient()

    # 1 & 2. Service lookup by item code FOOD001 fetches default price & GST (5% -> 2.5% + 2.5%)
    client.force_authenticate(user=staff)
    lookup_res = client.get(reverse("service-lookup"), {"code": "FOOD001"})
    assert lookup_res.status_code == status.HTTP_200_OK
    assert Decimal(lookup_res.data["default_price"]) == Decimal("500.00")
    assert Decimal(lookup_res.data["gst_rate"]) == Decimal("5.00")
    assert Decimal(lookup_res.data["cgst_rate"]) == Decimal("2.50")
    assert Decimal(lookup_res.data["sgst_rate"]) == Decimal("2.50")

    # 3 & 6. Quantity=2 on FOOD001 (₹500 incl. GST) -> taxable 952.38 + 23.81 CGST + 23.81 SGST = 1000.00
    calc_res = client.post(
        reverse("gst-calculate"),
        {
            "customer_state_code": "27",
            "invoice_date": "2026-06-15",
            "items": [
                {
                    "service_category": lookup_res.data["category"],
                    "sac_code": lookup_res.data["sac_code"],
                    "quantity": "2.00",
                    "unit_price": "500.00",
                }
            ],
        },
        format="json",
    )
    assert calc_res.status_code == status.HTTP_200_OK
    assert Decimal(calc_res.data["lines"][0]["taxable_value"]) == Decimal("952.38")
    assert Decimal(calc_res.data["lines"][0]["cgst_amount"]) == Decimal("23.81")
    assert Decimal(calc_res.data["lines"][0]["sgst_amount"]) == Decimal("23.81")
    assert Decimal(calc_res.data["summary"]["grand_total"]) == Decimal("1000.00")

    # 5. Accommodation GST slab selection: <= 7500 -> 5%, > 7500 -> 18%
    cot_svc = Service.objects.get(code="COT001")
    slab_low = client.get(reverse("service-lookup"), {"code": "COT001", "unit_price": "4500.00", "invoice_date": "2026-06-15"})
    assert Decimal(slab_low.data["gst_rate"]) == Decimal("5.00")
    slab_high = client.get(reverse("service-lookup"), {"code": "COT001", "unit_price": "8500.00", "invoice_date": "2026-06-15"})
    assert Decimal(slab_high.data["gst_rate"]) == Decimal("18.00")

    # 7. IGST calculation for inter-state recipient (state_code=29, RECIPIENT_LOCATION or explicit POS=29)
    igst_calc = client.post(
        reverse("gst-calculate"),
        {
            "customer_state_code": "29",
            "explicit_place_of_supply": "29",
            "invoice_date": "2026-06-15",
            "items": [
                {
                    "service_category": cot_svc.category_id,
                    "sac_code": "996311",
                    "quantity": "1.00",
                    "unit_price": "8500.00",
                }
            ],
        },
        format="json",
    )
    assert igst_calc.status_code == status.HTTP_200_OK
    assert Decimal(igst_calc.data["lines"][0]["taxable_value"]) == Decimal("7203.39")
    assert Decimal(igst_calc.data["lines"][0]["igst_amount"]) == Decimal("1296.61")
    assert Decimal(igst_calc.data["lines"][0]["cgst_amount"]) == Decimal("0.00")
    assert Decimal(igst_calc.data["lines"][0]["line_total"]) == Decimal("8500.00")

    # 4 & 8. Staff cannot override service default price; Manager can override and PriceAuditLog is created
    food_svc = Service.objects.get(code="FOOD001")
    staff_override_res = client.post(
        reverse("invoice-list"),
        {
            "customer": cust_intra.id,
            "invoice_date": "2026-06-15",
            "items": [
                {
                    "service": food_svc.id,
                    "service_category": food_svc.category_id,
                    "description": food_svc.name,
                    "quantity": "2.00",
                    "unit_price": "600.00",
                    "is_price_overridden": True,
                }
            ],
        },
        format="json",
    )
    assert staff_override_res.status_code == status.HTTP_400_BAD_REQUEST

    # Manager creates multi-service invoice with price override on FOOD001 (600) + HALL001 (35000)
    hall_svc = Service.objects.get(code="HALL001")
    client.force_authenticate(user=manager)
    inv_res = client.post(
        reverse("invoice-list"),
        {
            "customer": cust_intra.id,
            "invoice_date": "2026-06-15",
            "items": [
                {
                    "service": food_svc.id,
                    "service_category": food_svc.category_id,
                    "description": food_svc.name,
                    "quantity": "2.00",
                    "unit_price": "600.00",
                    "is_price_overridden": True,
                },
                {
                    "service": hall_svc.id,
                    "service_category": hall_svc.category_id,
                    "description": hall_svc.name,
                    "quantity": "1.00",
                    "unit_price": "35000.00",
                },
            ],
        },
        format="json",
    )
    assert inv_res.status_code == status.HTTP_201_CREATED
    inv_id = inv_res.data["id"]
    # FOOD001: 1200 incl. 5% (taxable 1142.86, GST 57.14); HALL001: 35000 incl. 18% (taxable 29661.02, GST 5338.98); Total = 36200.00
    assert Decimal(inv_res.data["grand_total"]) == Decimal("36200.00")
    expected_total_gst = Decimal("57.14") + Decimal("5338.98")
    assert Decimal(inv_res.data["cgst_amount"]) + Decimal(inv_res.data["sgst_amount"]) == expected_total_gst
    assert PriceAuditLog.objects.filter(invoice_id=inv_id, item_code="FOOD001").exists()

    # Issue invoice & record partial payment -> check balance_due
    issue_res = client.post(reverse("invoice-issue", args=[inv_id]))
    assert issue_res.status_code == status.HTTP_200_OK
    pay_res = client.post(
        reverse("payment-list"),
        {
            "customer": cust_intra.id,
            "amount": "10000.00",
            "payment_method": "UPI",
            "payment_date": "2026-06-15T12:00:00Z",
            "allocations": [{"invoice": inv_id, "allocated_amount": "10000.00"}],
        },
        format="json",
    )
    assert pay_res.status_code == status.HTTP_201_CREATED
    inv_after_pay = Invoice.objects.get(pk=inv_id)
    assert inv_after_pay.balance_due == Decimal("26200.00")

    # 14. Unauthorized GST modification by Staff is rejected (403)
    client.force_authenticate(user=staff)
    cfg = GSTConfiguration.objects.first()
    unauth_gst = client.patch(reverse("gst-configuration-detail", args=[cfg.id]), {"name": "Hacked"}, format="json")
    assert unauth_gst.status_code == status.HTTP_403_FORBIDDEN

    # 15. Historical invoice tax consistency when GST rule changes later
    food_rule = GSTRuleVersion.objects.filter(configuration__service_category_id=food_svc.category_id).first()
    food_rule.gst_rate = Decimal("12.00")
    food_rule.cgst_rate = Decimal("6.00")
    food_rule.sgst_rate = Decimal("6.00")
    food_rule.save()
    inv_obj = Invoice.objects.get(pk=inv_id)
    assert inv_obj.grand_total == Decimal("36200.00")
    assert inv_obj.items.get(item_code="FOOD001").gst_rate == Decimal("5.00")

    # 11, 12, 13. Calendar report & date-range financial/GST reports
    client.force_authenticate(user=accountant)
    cal_res = client.get(reverse("report-calendar"), {"view": "monthly", "date": "2026-06-15"})
    assert cal_res.status_code == status.HTTP_200_OK
    summary = cal_res.data["selected_day_summary"]
    assert summary["invoice_count"] == 1
    assert Decimal(summary["total_sales"]) == Decimal("36200.00")
    assert Decimal(summary["total_gst"]) == expected_total_gst
    assert Decimal(summary["pending_amount"]) == Decimal("26200.00")

    fin_res = client.get(reverse("report-financial"), {"range": "custom", "date_from": "2026-06-01", "date_to": "2026-06-30"})
    assert fin_res.status_code == status.HTTP_200_OK
    assert Decimal(fin_res.data["summary"]["invoiced_grand_revenue"]) == Decimal("36200.00")

    gst_rep_res = client.get(reverse("report-gst"), {"range": "custom", "date_from": "2026-06-01", "date_to": "2026-06-30"})
    assert gst_rep_res.status_code == status.HTTP_200_OK
    assert Decimal(gst_rep_res.data["summary"]["cgst_total"]) + Decimal(gst_rep_res.data["summary"]["sgst_total"]) == expected_total_gst
