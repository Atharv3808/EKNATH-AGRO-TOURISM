from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from apps.billing.utils import amount_to_marathi_words
from apps.catalog.models import Service
from apps.core.models import BusinessProfile, BusinessSettings, FinancialYear
from apps.customers.models import Customer
from apps.gst.models import GSTRuleVersion, RuleApprovalStatus

User = get_user_model()


def test_amount_to_marathi_words():
    assert amount_to_marathi_words(Decimal("12600.00")) == "बारा हजार सहाशे रुपये फक्त"
    assert amount_to_marathi_words(Decimal("5000.00")) == "पाच हजार रुपये फक्त"
    assert amount_to_marathi_words(Decimal("10000.00")) == "दहा हजार रुपये फक्त"


@pytest.mark.django_db
def test_pin_login_sub_services_bilingual_pdf_and_ca_excel():
    call_command("seed_defaults")
    call_command("seed_gst_categories")
    GSTRuleVersion.objects.update(approval_status=RuleApprovalStatus.APPROVED, verified_by_ca=True)
    call_command("seed_catalog")
    call_command("seed_sub_services")

    admin_role, _ = Role.objects.get_or_create(code=RoleCode.ADMIN, defaults={"name": "Admin"})
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    admin = User.objects.create_user(email="owner@eknath.in", username="owner", password="Password123!", first_name="मालक", role=admin_role)
    staff = User.objects.create_user(email="ramesh@eknath.in", username="ramesh", password="Password123!", first_name="रमेश", role=staff_role)

    client = APIClient()
    client.force_authenticate(user=admin)

    # 1. Admin sets 4-digit PIN for Ramesh
    pin_res = client.post(reverse("user-set-pin", args=[staff.id]), {"pin": "4321"}, format="json")
    assert pin_res.status_code == status.HTTP_200_OK
    assert pin_res.data["has_pin"] is True

    # 2. Public PIN users endpoint lists Ramesh without sensitive fields
    anon = APIClient()
    users_res = anon.get(reverse("auth-pin-users"))
    assert users_res.status_code == status.HTTP_200_OK
    assert any(u["id"] == staff.id and "password" not in u for u in users_res.data)

    # 3. Wrong PIN fails, right PIN succeeds
    assert anon.post(reverse("auth-pin-login"), {"user_id": staff.id, "pin": "0000"}, format="json").status_code == status.HTTP_401_UNAUTHORIZED
    ok_pin = anon.post(reverse("auth-pin-login"), {"user_id": staff.id, "pin": "4321"}, format="json")
    assert ok_pin.status_code == status.HTTP_200_OK
    assert "access" in ok_pin.data and ok_pin.data["user"]["email"] == "ramesh@eknath.in"

    # 4. Create multi-item mixed-rate (5% + 18%) bill using sub-services & Marathi customer name
    cottage = Service.objects.get(code="COT001")
    thali = Service.objects.get(code="SUB_VEG_THALI")
    extra_bed = Service.objects.get(code="SUB_EXTRA_BED")
    bonfire = Service.objects.get(code="SUB_BONFIRE")

    cust = Customer.objects.create(name="पाटील सर", mobile="9876543210", state="Maharashtra", state_code="27")
    staff_client = APIClient()
    staff_client.credentials(HTTP_AUTHORIZATION=f"Bearer {ok_pin.data['access']}")

    inv_res = staff_client.post(
        reverse("invoice-list"),
        {
            "customer": cust.id,
            "items": [
                {"service": cottage.id, "description": cottage.name_mr, "quantity": "2", "unit_price": str(cottage.base_price), "is_tax_inclusive": True},
                {"service": thali.id, "description": thali.name_mr, "quantity": "4", "unit_price": str(thali.base_price), "is_tax_inclusive": True},
                {"service": extra_bed.id, "description": extra_bed.name_mr, "quantity": "2", "unit_price": str(extra_bed.base_price), "is_tax_inclusive": True},
                {"service": bonfire.id, "description": bonfire.name_mr, "quantity": "1", "unit_price": str(bonfire.base_price), "is_tax_inclusive": True},
            ],
        },
        format="json",
    )
    assert inv_res.status_code == status.HTTP_201_CREATED, inv_res.data
    inv_id = inv_res.data["id"]

    # Mixed rate breakdown exposes both 5% and 18%
    rates = {Decimal(r["gst_rate"]) for r in inv_res.data["rate_wise_breakdown"]}
    assert rates == {Decimal("5.00"), Decimal("18.00")}
    assert "रुपये" in inv_res.data["amount_in_words_mr"]
    assert "wa.me/919876543210" in inv_res.data["whatsapp_share_url"]

    # Issue invoice & verify Marathi PDF generation
    assert staff_client.post(reverse("invoice-issue", args=[inv_id])).status_code == status.HTTP_200_OK
    mr_pdf = staff_client.get(reverse("invoice-pdf", args=[inv_id]), {"lang": "mr"})
    assert mr_pdf.status_code == status.HTTP_200_OK
    assert mr_pdf.content.startswith(b"%PDF-")

    # 5. Owner dashboard today_summary & multi-sheet CA Excel export
    client.force_authenticate(user=admin)
    dash = client.get(reverse("dashboard-summary"), {"range": "today"})
    assert dash.status_code == status.HTTP_200_OK
    assert "today_summary" in dash.data
    assert Decimal(dash.data["today_summary"]["invoiced_total"]) == Decimal(inv_res.data["grand_total"])

    xlsx_res = client.get(reverse("report-export"), {"type": "gst", "export_format": "xlsx", "range": "month"})
    assert xlsx_res.status_code == status.HTTP_200_OK
    wb = load_workbook(BytesIO(xlsx_res.content))
    assert "GST Summary" in wb.sheetnames
    assert "Rate-Wise GST" in wb.sheetnames
    assert "Service-Wise GST" in wb.sheetnames
    assert "Invoice Register" in wb.sheetnames
