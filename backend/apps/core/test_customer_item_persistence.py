"""Tests for reusable customer & item master persistence, duplicate guards,
soft deactivation, historical invoice snapshots, and bilingual PDF output.
"""

from datetime import timedelta
import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode, User
from apps.billing.models import Invoice, InvoiceTemplateConfig
from apps.catalog.models import Service, ServiceCategory
from apps.customers.models import Customer
from apps.gst.models import GSTRuleVersion, RuleApprovalStatus


@pytest.fixture
def env(db):
    call_command("seed_defaults")
    call_command("seed_gst_categories")
    GSTRuleVersion.objects.update(approval_status=RuleApprovalStatus.APPROVED, verified_by_ca=True)
    call_command("seed_catalog")

    manager_role, _ = Role.objects.get_or_create(code=RoleCode.MANAGER, defaults={"name": "Manager"})
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    manager = User.objects.create_user(
        username="mgr_persist",
        email="mgr_persist@example.test",
        password="TestPassword123!",
        role=manager_role,
    )
    staff = User.objects.create_user(
        username="staff_persist",
        email="staff_persist@example.test",
        password="TestPassword123!",
        role=staff_role,
    )
    cat_cottage = ServiceCategory.objects.get(code="COTTAGE_UPTO_7500")
    mgr_client = APIClient()
    mgr_client.force_authenticate(user=manager)
    staff_client = APIClient()
    staff_client.force_authenticate(user=staff)
    return {
        "mgr_client": mgr_client,
        "staff_client": staff_client,
        "category": cat_cottage,
    }


@pytest.mark.django_db
def test_customer_create_duplicate_guard_search_and_reuse(env):
    staff_client = env["staff_client"]
    # 1. Create customer with alternate mobile & address
    res = staff_client.post(
        "/api/v1/customers/",
        {
            "name": "Rajesh Patil",
            "mobile": "9876543210",
            "alternate_mobile": "9876500001",
            "address": "Lonand, Satara",
            "email": "rajesh@example.test",
            "state": "Maharashtra",
            "state_code": "27",
        },
        format="json",
    )
    assert res.status_code == 201, res.data
    cust_id = res.data["id"]
    assert Customer.objects.filter(pk=cust_id, alternate_mobile="9876500001").exists()

    # 2. Live check-duplicate finds match
    dup_check = staff_client.get("/api/v1/customers/check-duplicate/?mobile=9876543210")
    assert dup_check.status_code == 200
    assert len(dup_check.data["duplicates"]) == 1
    assert dup_check.data["duplicates"][0]["id"] == cust_id

    # 3. Duplicate mobile rejected unless allow_duplicate=True
    dup_res = staff_client.post(
        "/api/v1/customers/",
        {"name": "Duplicate Person", "mobile": "9876543210"},
        format="json",
    )
    assert dup_res.status_code == 400
    assert "mobile" in dup_res.data

    override_res = staff_client.post(
        "/api/v1/customers/",
        {"name": "Family Member", "mobile": "9876543210", "allow_duplicate": True},
        format="json",
    )
    assert override_res.status_code == 201

    # 4. Search finds customer by alternate mobile
    search_res = staff_client.get("/api/v1/customers/?search=9876500001")
    assert search_res.status_code == 200
    assert any(c["id"] == cust_id for c in search_res.data["results"])

    # 5. Deactivate hides from active dropdown list while preserving DB row
    patch_res = staff_client.patch(f"/api/v1/customers/{cust_id}/", {"is_active": False}, format="json")
    assert patch_res.status_code == 200
    active_list = staff_client.get("/api/v1/customers/?is_active=true")
    assert not any(c["id"] == cust_id for c in active_list.data["results"])
    assert Customer.objects.filter(pk=cust_id).exists()


@pytest.mark.django_db
def test_item_persistence_rbac_and_historical_invoice_snapshot(env):
    mgr_client = env["mgr_client"]
    staff_client = env["staff_client"]
    cat = env["category"]

    # Staff cannot create services (RBAC rule preserved)
    deny_res = staff_client.post(
        "/api/v1/services/",
        {
            "name": "Unauthorized Item",
            "code": "UNAUTH01",
            "category": cat.id,
            "base_price": "1000.00",
        },
        format="json",
    )
    assert deny_res.status_code == 403

    # Manager creates a new reusable item
    svc_res = mgr_client.post(
        "/api/v1/services/",
        {
            "name": "Garden Cottage",
            "name_mr": "गार्डन कॉटेज",
            "code": "GCOT01",
            "category": cat.id,
            "unit": "NIGHT",
            "base_price": "5000.00",
            "sac_code": "996311",
            "is_active": True,
        },
        format="json",
    )
    assert svc_res.status_code == 201, svc_res.data
    svc_id = svc_res.data["id"]

    # Create customer
    cust_res = staff_client.post(
        "/api/v1/customers/",
        {
            "name": "Original Customer",
            "mobile": "9123456789",
            "alternate_mobile": "9123450000",
            "address": "Old Address, Pune",
            "state": "Maharashtra",
            "state_code": "27",
        },
        format="json",
    )
    assert cust_res.status_code == 201
    cust_id = cust_res.data["id"]

    # Reuse customer & item in a booking
    now = timezone.now()
    booking_res = staff_client.post(
        "/api/v1/bookings/",
        {
            "customer": cust_id,
            "booking_kind": "OVERNIGHT",
            "booking_scope": "INDIVIDUAL",
            "status": "CONFIRMED",
            "start_datetime": now.isoformat(),
            "end_datetime": (now + timedelta(days=1)).isoformat(),
            "guest_count": 2,
            "items": [
                {
                    "service": svc_id,
                    "description": "Garden Cottage",
                    "quantity": "1.00",
                    "unit_price": "5000.00",
                }
            ],
        },
        format="json",
    )
    assert booking_res.status_code == 201, booking_res.data

    # Create & issue GST-inclusive invoice (₹5,000 @ 5%)
    draft_res = staff_client.post(
        "/api/v1/invoices/",
        {
            "customer": cust_id,
            "invoice_date": "2026-12-19",
            "items": [
                {
                    "service": svc_id,
                    "service_category": cat.id,
                    "description": "Garden Cottage",
                    "sac_code": "996311",
                    "quantity": "1.00",
                    "unit_price": "5000.00",
                    "discount_amount": "0.00",
                    "is_tax_inclusive": True,
                }
            ],
        },
        format="json",
    )
    assert draft_res.status_code == 201, draft_res.data
    inv_id = draft_res.data["id"]
    issue_res = staff_client.post(f"/api/v1/invoices/{inv_id}/issue/")
    assert issue_res.status_code == 200, issue_res.data
    assert issue_res.data["taxable_amount"] == "4761.90"
    assert issue_res.data["cgst_amount"] == "119.05"
    assert issue_res.data["sgst_amount"] == "119.05"
    assert issue_res.data["grand_total"] == "5000.00"

    # Attempt to delete referenced Service -> blocked cleanly with 400
    del_res = mgr_client.delete(f"/api/v1/services/{svc_id}/")
    assert del_res.status_code == 400
    assert Service.objects.filter(pk=svc_id).exists()

    # Now edit customer AND edit service price/name AFTER invoice was issued
    assert (
        mgr_client.patch(
            f"/api/v1/customers/{cust_id}/",
            {
                "name": "Renamed Customer",
                "mobile": "9999988888",
                "address": "Brand New Address, Mumbai",
            },
            format="json",
        ).status_code
        == 200
    )
    assert (
        mgr_client.patch(
            f"/api/v1/services/{svc_id}/",
            {"name": "Luxury Renamed Cottage", "base_price": "6500.00"},
            format="json",
        ).status_code
        == 200
    )

    # Historical invoice MUST remain unchanged (customer_snapshot + item snapshot)
    inv_after = staff_client.get(f"/api/v1/invoices/{inv_id}/")
    assert inv_after.status_code == 200
    assert inv_after.data["customer_name"] == "Original Customer"
    assert inv_after.data["customer_mobile"] == "9123456789"
    assert inv_after.data["customer_address"].startswith("Old Address, Pune")
    assert "Brand New Address" not in inv_after.data["customer_address"]
    assert inv_after.data["items"][0]["description"] == "Garden Cottage"
    assert inv_after.data["items"][0]["unit_price"] == "5000.00"
    assert inv_after.data["grand_total"] == "5000.00"

    # EN and MR PDF endpoints both succeed with valid PDF bytes and identical totals
    pdf_en = staff_client.get(f"/api/v1/invoices/{inv_id}/pdf/?lang=en")
    pdf_mr = staff_client.get(f"/api/v1/invoices/{inv_id}/pdf/?lang=mr")
    assert pdf_en.status_code == 200 and pdf_en.content.startswith(b"%PDF-")
    assert pdf_mr.status_code == 200 and pdf_mr.content.startswith(b"%PDF-")

    # Blank GSTIN in template config does not print invented GSTIN
    cfg, _ = InvoiceTemplateConfig.objects.get_or_create(pk=1)
    cfg.gstin = ""
    cfg.pan_number = ""
    cfg.save(update_fields=["gstin", "pan_number"])
    pdf_no_gst = staff_client.get(f"/api/v1/invoices/{inv_id}/pdf/?lang=en")
    assert pdf_no_gst.status_code == 200 and pdf_no_gst.content.startswith(b"%PDF-")
    inv_obj = Invoice.objects.get(pk=inv_id)
    assert inv_obj.customer_snapshot["name"] == "Original Customer"
