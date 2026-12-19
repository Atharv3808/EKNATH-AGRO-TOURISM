import os
from datetime import date, timedelta
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from apps.catalog.models import Resource, ResourceType, Service, ServiceCategory, ServiceUnit
from apps.core.models import BusinessProfile, BusinessSettings, FinancialYear
from apps.core.tasks import cleanup_old_backups
from apps.gst.models import GSTConfiguration, GSTRuleVersion, RuleApprovalStatus

User = get_user_model()


@pytest.mark.django_db
def test_full_e2e_operations_billing_payment_and_reporting_flow(tmp_path):
    # 1. Seed roles, staff/accountant users, business profile, FY, GST rule, service & resource
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    acc_role, _ = Role.objects.get_or_create(code=RoleCode.ACCOUNTANT, defaults={"name": "Accountant"})
    staff = User.objects.create_user(email="e2estaff@eknath.in", username="e2estaff@eknath.in", password="Password123!", role=staff_role)
    acc = User.objects.create_user(email="e2eacc@eknath.in", username="e2eacc@eknath.in", password="Password123!", role=acc_role)

    profile = BusinessProfile.objects.create(business_name="Eknath Agro Tourism", state_code="27")
    BusinessSettings.objects.create(business_profile=profile, invoice_prefix="EAT", invoice_number_padding=4)
    FinancialYear.objects.create(code="2026-27", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31), is_active=True)

    cat = ServiceCategory.objects.create(name="Accommodation", code="ACCOM", sort_order=1)
    svc = Service.objects.create(category=cat, name="Agro Cottage", code="COT-E2E", unit=ServiceUnit.NIGHT, base_price=Decimal("4000.00"), sac_code="996311")
    res = Resource.objects.create(resource_type=ResourceType.COTTAGE, name="Cottage E2E", code="COT-E2E-01", service=svc, capacity=4, base_rate=Decimal("4000.00"))
    cfg = GSTConfiguration.objects.create(code="ACCOM-E2E", name="Accommodation", service_category=cat, sac_code="996311")
    GSTRuleVersion.objects.create(
        configuration=cfg,
        version_number=1,
        gst_rate=Decimal("5.00"),
        cgst_rate=Decimal("2.50"),
        sgst_rate=Decimal("2.50"),
        igst_rate=Decimal("5.00"),
        effective_from=date(2026, 4, 1),
        approval_status=RuleApprovalStatus.APPROVED,
        verified_by_ca=True,
    )

    client = APIClient()
    client.force_authenticate(user=staff)

    # 2. Create Booking with new customer + initial advance
    now = timezone.now()
    bkg_res = client.post(
        reverse("booking-list"),
        {
            "new_customer": {"name": "Prasad Patwardhan", "mobile": "9876543299"},
            "status": "CONFIRMED",
            "start_datetime": now.isoformat(),
            "end_datetime": (now + timedelta(days=1)).isoformat(),
            "guest_count": 2,
            "items": [{"service": svc.id, "resource": res.id, "description": "Agro Cottage", "quantity": "1.00", "unit_price": "4000.00"}],
            "initial_advance": {"amount": "1000.00", "payment_method": "UPI", "transaction_reference": "E2E-ADV-1"},
        },
        format="json",
    )
    assert bkg_res.status_code == status.HTTP_201_CREATED
    bkg_id = bkg_res.data["id"]
    cust_id = bkg_res.data["customer"]

    # 3. Check-in
    assert client.post(reverse("booking-check-in", args=[bkg_id]), {}, format="json").status_code == status.HTTP_200_OK

    # 4. Convert Booking to Invoice & Issue
    inv_res = client.post(
        reverse("invoice-from-booking"),
        {"booking_id": bkg_id, "advance_received": "1000.00"},
        format="json",
    )
    assert inv_res.status_code == status.HTTP_201_CREATED
    inv_id = inv_res.data["id"]

    issue_res = client.post(reverse("invoice-issue", args=[inv_id]))
    assert issue_res.status_code == status.HTTP_200_OK
    assert issue_res.data["invoice_number"] == "EAT/2026-27/0001"
    assert Decimal(issue_res.data["grand_total"]) == Decimal("4000.00")
    assert Decimal(issue_res.data["balance_due"]) == Decimal("3000.00")

    # 5. Record Final Payment -> Invoice PAID & Booking Ledger synchronized
    pay_res = client.post(
        reverse("payment-list"),
        {
            "customer": cust_id,
            "booking": bkg_id,
            "payment_type": "FINAL",
            "payment_method": "CASH",
            "amount": "3000.00",
            "allocations": [{"invoice": inv_id, "allocated_amount": "3000.00"}],
        },
        format="json",
    )
    assert pay_res.status_code == status.HTTP_201_CREATED

    # 6. Check-out & verify PDF + Reports
    assert client.post(reverse("booking-check-out", args=[bkg_id]), {}, format="json").status_code == status.HTTP_200_OK
    assert client.get(reverse("invoice-pdf", args=[inv_id])).content.startswith(b"%PDF-")

    client.force_authenticate(user=acc)
    gst_rep = client.get(reverse("report-gst"))
    assert gst_rep.status_code == status.HTTP_200_OK
    assert Decimal(gst_rep.data["summary"]["total_inclusive_sales"]) == Decimal("4000.00")
    assert Decimal(gst_rep.data["summary"]["taxable_sales"]) == Decimal("3809.52")
    assert Decimal(gst_rep.data["summary"]["cgst_total"]) == Decimal("95.24")
    assert Decimal(gst_rep.data["summary"]["sgst_total"]) == Decimal("95.24")

    # 7. Verify backup retention cleanup helper
    old_file = tmp_path / "old_backup.sql.gz"
    new_file = tmp_path / "new_backup.sql.gz"
    old_file.write_bytes(b"old")
    new_file.write_bytes(b"new")
    old_ts = timezone.now().timestamp() - (40 * 86400)
    os.utime(old_file, (old_ts, old_ts))

    removed = cleanup_old_backups(tmp_path, retention_days=30)
    assert removed == 1
    assert not old_file.exists()
    assert new_file.exists()
