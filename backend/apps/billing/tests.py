from datetime import date, timedelta
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from apps.billing.utils import amount_to_indian_words
from apps.bookings.models import Booking, BookingItem, BookingStatus
from apps.catalog.models import Resource, ResourceType, Service, ServiceCategory, ServiceUnit
from apps.core.models import BusinessProfile, BusinessSettings, FinancialYear
from apps.customers.models import Customer
from apps.gst.models import GSTConfiguration, GSTRuleVersion, RuleApprovalStatus

User = get_user_model()


@pytest.mark.django_db
def test_unclassified_line_requires_reviewed_gst(billing_env):
    client = APIClient()
    client.force_authenticate(user=billing_env["staff"])
    response = client.post(reverse("invoice-list"), {
        "customer": billing_env["customer"].id,
        "items": [{"description": "Unclassified service", "quantity": "1.00", "unit_price": "4500.00"}],
    }, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "No approved GST rule" in str(response.data)


@pytest.mark.django_db
def test_resource_booking_uses_linked_service_for_gst(billing_env):
    # Existing approved master rules may predate the optional CA metadata.
    billing_env["rule"].verified_by_ca = False
    billing_env["rule"].save(update_fields=["verified_by_ca"])
    resource = Resource.objects.create(code="COT-R1", name="Cottage 1", resource_type=ResourceType.COTTAGE,
        service=billing_env["svc"], base_rate=Decimal("4000.00"))
    now = timezone.now()
    booking = Booking.objects.create(booking_reference="BKG-RESOURCE-TEST", customer=billing_env["customer"],
        status=BookingStatus.CONFIRMED, start_datetime=now, end_datetime=now + timedelta(days=1), guest_count=2)
    item = BookingItem.objects.create(booking=booking, resource=resource, description=resource.name,
        quantity=Decimal("1"), unit_price=resource.base_rate, start_datetime=now, end_datetime=now + timedelta(days=1))
    client = APIClient()
    client.force_authenticate(user=billing_env["staff"])
    preview = client.get(reverse("invoice-booking-preview"), {"booking_id": booking.id})
    assert preview.status_code == 200
    assert not preview.data["items"][0]["gst_rule_missing"]
    assert Decimal(preview.data["items"][0]["line_total"]) == Decimal("4000.00")
    response = client.post(reverse("invoice-from-booking"), {"booking_id": booking.id, "booking_item_ids": [item.id]}, format="json")
    assert response.status_code == status.HTTP_201_CREATED, response.data
    assert Decimal(response.data["taxable_amount"]) == Decimal("3809.52")
    assert Decimal(response.data["cgst_amount"]) == Decimal("95.24")
    assert Decimal(response.data["sgst_amount"]) == Decimal("95.24")
    assert Decimal(response.data["grand_total"]) == Decimal("4000.00")
    assert response.data["items"][0]["service"] == billing_env["svc"].id
    issued = client.post(reverse("invoice-issue", args=[response.data["id"]]))
    assert issued.status_code == 200
    from apps.reports.services import build_gst_report
    invoice_date = date.fromisoformat(issued.data["invoice_date"])
    report = build_gst_report(invoice_date, invoice_date)
    assert Decimal(report["summary"]["cgst_total"]) == Decimal("95.24")
    assert Decimal(report["summary"]["sgst_total"]) == Decimal("95.24")


@pytest.fixture
def billing_env(db):
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    mgr_role, _ = Role.objects.get_or_create(code=RoleCode.MANAGER, defaults={"name": "Manager"})
    staff = User.objects.create_user(email="bilstaff@eknath.in", username="bilstaff@eknath.in", password="Password123!", role=staff_role)
    manager = User.objects.create_user(email="bilmgr@eknath.in", username="bilmgr@eknath.in", password="Password123!", role=mgr_role)

    profile = BusinessProfile.objects.create(business_name="Eknath Agro Tourism", state_code="27")
    BusinessSettings.objects.create(business_profile=profile, invoice_prefix="EAT", invoice_number_padding=4)
    fy = FinancialYear.objects.create(code="2026-27", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31), is_active=True)

    cat = ServiceCategory.objects.create(name="Accommodation", code="ACCOM", sort_order=1)
    svc = Service.objects.create(category=cat, name="Cottage Stay", code="COT", unit=ServiceUnit.NIGHT, base_price=Decimal("4000.00"), sac_code="996311")
    cfg = GSTConfiguration.objects.create(code="ACCOM-GST", name="Accommodation", service_category=cat, sac_code="996311")
    rule = GSTRuleVersion.objects.create(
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
    customer = Customer.objects.create(name="Vikram Kulkarni", mobile="9876543219", state="Maharashtra", state_code="27")
    return {
        "staff": staff,
        "manager": manager,
        "fy": fy,
        "svc": svc,
        "cfg": cfg,
        "rule": rule,
        "customer": customer,
    }


def test_amount_to_indian_words():
    assert amount_to_indian_words(Decimal("125450.50")) == (
        "Rupees One Lakh Twenty Five Thousand Four Hundred Fifty and Fifty Paise Only"
    )
    assert amount_to_indian_words(Decimal("0.00")) == "Rupees Zero Only"


@pytest.mark.django_db
def test_invoice_lifecycle_numbering_snapshot_pdf_and_credit_note(billing_env):
    client = APIClient()
    client.force_authenticate(user=billing_env["staff"])

    # Create draft invoice
    res = client.post(
        reverse("invoice-list"),
        {
            "customer": billing_env["customer"].id,
            "advance_received": "2000.00",
            "items": [
                {
                    "service": billing_env["svc"].id,
                    "gst_configuration": billing_env["cfg"].id,
                    "description": "Cottage Stay (2 Nights)",
                    "quantity": "2.00",
                    "unit_price": "4000.00",
                    "discount_amount": "0.00",
                }
            ],
        },
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED
    inv_id = res.data["id"]
    assert res.data["status"] == "DRAFT"
    assert Decimal(res.data["taxable_amount"]) == Decimal("7619.05")
    assert Decimal(res.data["cgst_amount"]) == Decimal("190.48")
    assert Decimal(res.data["sgst_amount"]) == Decimal("190.47")
    assert Decimal(res.data["grand_total"]) == Decimal("8000.00")
    assert Decimal(res.data["balance_due"]) == Decimal("6000.00")
    assert "Rupees Eight Thousand Only" in res.data["amount_in_words"]

    # Issue invoice -> sequential number + tax snapshot
    issue_res = client.post(reverse("invoice-issue", args=[inv_id]))
    assert issue_res.status_code == status.HTTP_200_OK
    assert issue_res.data["invoice_number"] == "EAT/2026-27/0001"
    assert issue_res.data["status"] == "PARTIALLY_PAID"
    assert issue_res.data["tax_snapshot"]["business_gstin"] == "27ADGFS3125H1Z4"

    # Issued invoice cannot be edited or deleted
    assert client.patch(reverse("invoice-detail", args=[inv_id]), {"notes": "edit"}, format="json").status_code == status.HTTP_400_BAD_REQUEST
    assert client.delete(reverse("invoice-detail", args=[inv_id])).status_code == status.HTTP_400_BAD_REQUEST

    # Duplicate as draft
    dup_res = client.post(reverse("invoice-duplicate", args=[inv_id]))
    assert dup_res.status_code == status.HTTP_201_CREATED
    assert dup_res.data["status"] == "DRAFT"
    assert dup_res.data["invoice_number"] is None

    # PDF generation returns valid PDF bytes
    pdf_res = client.get(reverse("invoice-pdf", args=[inv_id]))
    assert pdf_res.status_code == status.HTTP_200_OK
    assert pdf_res["Content-Type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")

    # Manager creates & issues Credit Note against issued invoice
    client.force_authenticate(user=billing_env["manager"])
    cn_res = client.post(
        reverse("invoice-create-credit-note", args=[inv_id]),
        {
            "items": [
                {
                    "description": "Discount adjustment",
                    "sac_code": "996311",
                    "quantity": "1.00",
                    "unit_price": "1000.00",
                }
            ]
        },
        format="json",
    )
    assert cn_res.status_code == status.HTTP_201_CREATED
    cn_issue = client.post(reverse("invoice-issue", args=[cn_res.data["id"]]))
    assert cn_issue.status_code == status.HTTP_200_OK
    assert cn_issue.data["invoice_number"] == "EAT-CN/2026-27/0002"


@pytest.mark.django_db
def test_multiple_invoices_from_single_booking(billing_env):
    now = timezone.now()
    booking = Booking.objects.create(
        booking_reference="BKG-202612-0099",
        customer=billing_env["customer"],
        status=BookingStatus.CONFIRMED,
        start_datetime=now,
        end_datetime=now + timedelta(days=1),
        guest_count=2,
    )
    bi1 = BookingItem.objects.create(
        booking=booking,
        service=billing_env["svc"],
        description="Cottage Stay",
        quantity=Decimal("1.00"),
        unit_price=Decimal("4000.00"),
        start_datetime=now,
        end_datetime=now + timedelta(days=1),
    )
    bi2 = BookingItem.objects.create(
        booking=booking,
        service=billing_env["svc"],
        description="Extra Meals",
        quantity=Decimal("2.00"),
        unit_price=Decimal("500.00"),
        start_datetime=now,
        end_datetime=now + timedelta(days=1),
    )

    client = APIClient()
    client.force_authenticate(user=billing_env["staff"])

    inv1 = client.post(
        reverse("invoice-from-booking"),
        {"booking_id": booking.id, "booking_item_ids": [bi1.id]},
        format="json",
    )
    inv2 = client.post(
        reverse("invoice-from-booking"),
        {"booking_id": booking.id, "booking_item_ids": [bi2.id]},
        format="json",
    )
    assert inv1.status_code == status.HTTP_201_CREATED
    assert inv2.status_code == status.HTTP_201_CREATED
    assert booking.invoices.count() == 2


@pytest.mark.django_db
def test_invoice_template_customization_permissions_and_snapshot_immutability(billing_env):
    from django.contrib.auth import get_user_model
    from apps.accounts.models import Role, RoleCode

    User = get_user_model()
    admin_role, _ = Role.objects.get_or_create(code=RoleCode.ADMIN, defaults={"name": "Admin"})
    admin_user = User.objects.create_user(
        username="admin_tpl",
        email="admin_tpl@eknath.in",
        password="pass",
        role=admin_role,
    )

    client = APIClient()

    # Staff can read template config, but cannot edit
    client.force_authenticate(user=billing_env["staff"])
    get_res = client.get(reverse("invoice-template"))
    assert get_res.status_code == status.HTTP_200_OK
    assert get_res.data["gstin"] == "27ADGFS3125H1Z4"

    forbidden_res = client.patch(
        reverse("invoice-template"),
        {"business_name_en": "UNAUTHORIZED EDIT"},
        format="json",
    )
    assert forbidden_res.status_code == status.HTTP_403_FORBIDDEN

    # Issue an invoice with default template
    create_res = client.post(
        reverse("invoice-list"),
        {
            "customer": billing_env["customer"].id,
            "items": [
                {
                    "service": billing_env["svc"].id,
                    "description": "Accommodation Charges (निवास व्यवस्था)",
                    "quantity": "1.00",
                    "unit_price": "4000.00",
                }
            ],
        },
        format="json",
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    inv_id = create_res.data["id"]

    issue_res = client.post(reverse("invoice-issue", args=[inv_id]))
    assert issue_res.status_code == status.HTTP_200_OK
    assert issue_res.data["template_config"]["business_name_en"] == "EKNATH AGRO TOURISM, LONAND"

    # Admin updates template config
    client.force_authenticate(user=admin_user)
    patch_res = client.patch(
        reverse("invoice-template"),
        {"business_name_en": "EKNATH RESORT UPDATED", "primary_color": "#F26841"},
        format="json",
    )
    assert patch_res.status_code == status.HTTP_200_OK
    assert patch_res.data["business_name_en"] == "EKNATH RESORT UPDATED"

    # Previously issued invoice keeps its original snapshot unchanged
    issued_detail = client.get(reverse("invoice-detail", args=[inv_id]))
    assert issued_detail.status_code == status.HTTP_200_OK
    assert issued_detail.data["template_config"]["business_name_en"] == "EKNATH AGRO TOURISM, LONAND"
    assert issued_detail.data["template_config"]["primary_color"] == "#7F1D1D"

    # PDF generation succeeds with bilingual description
    pdf_res = client.get(reverse("invoice-pdf", args=[inv_id]))
    assert pdf_res.status_code == status.HTTP_200_OK
    assert pdf_res.content.startswith(b"%PDF-")

    # Reset restores defaults
    reset_res = client.post(reverse("invoice-template-reset"))
    assert reset_res.status_code == status.HTTP_200_OK
    assert reset_res.data["business_name_en"] == "EKNATH AGRO TOURISM, LONAND"


@pytest.mark.django_db
def test_booking_to_billing_workflow_advance_deduction_and_duplicate_guard(billing_env):
    now = timezone.now()
    client = APIClient()
    client.force_authenticate(user=billing_env["staff"])

    # 1. Create booking with initial advance of ₹3,000 on ₹10,000 service
    bkg_res = client.post(
        reverse("booking-list"),
        {
            "customer": billing_env["customer"].id,
            "booking_kind": "OVERNIGHT",
            "status": "CONFIRMED",
            "start_datetime": now.isoformat(),
            "end_datetime": (now + timedelta(days=2)).isoformat(),
            "guest_count": 2,
            "items": [
                {
                    "service": billing_env["svc"].id,
                    "description": "Cottage Stay",
                    "quantity": "2.00",
                    "unit_price": "5000.00",
                }
            ],
            "initial_advance": {"amount": "3000.00", "payment_method": "UPI"},
        },
        format="json",
    )
    assert bkg_res.status_code == status.HTTP_201_CREATED
    bkg_id = bkg_res.data["id"]

    # 2. Booking appears automatically in Pending Bills
    pending_res = client.get("/api/v1/bookings/pending-bills/?billing_status=NOT_BILLED")
    assert pending_res.status_code == status.HTTP_200_OK
    ids = [b["id"] for b in pending_res.data["results"]]
    assert bkg_id in ids

    # 3. Generate invoice from booking (carries over ₹3,000 advance automatically)
    gen_res = client.post(
        reverse("invoice-from-booking"),
        {"booking_id": bkg_id},
        format="json",
    )
    assert gen_res.status_code == status.HTTP_201_CREATED
    inv_id = gen_res.data["id"]
    assert gen_res.data["advance_received"] == "3000.00"
    grand_total = Decimal(gen_res.data["grand_total"])
    assert Decimal(gen_res.data["balance_due"]) == grand_total - Decimal("3000.00")

    # 4. Duplicate full-booking invoice is prevented
    dup_res = client.post(
        reverse("invoice-from-booking"),
        {"booking_id": bkg_id},
        format="json",
    )
    assert dup_res.status_code == status.HTTP_400_BAD_REQUEST

    # 5. Issue invoice, then record remaining balance payment -> PAID
    issue_res = client.post(reverse("invoice-issue", args=[inv_id]))
    assert issue_res.status_code == status.HTTP_200_OK
    balance_due = issue_res.data["balance_due"]

    pay_res = client.post(
        reverse("payment-list"),
        {
            "customer": billing_env["customer"].id,
            "booking": bkg_id,
            "payment_type": "FINAL",
            "payment_method": "UPI",
            "amount": balance_due,
            "allocations": [{"invoice": inv_id, "allocated_amount": balance_due}],
        },
        format="json",
    )
    assert pay_res.status_code == status.HTTP_201_CREATED

    bkg_after = client.get(reverse("booking-detail", args=[bkg_id]))
    assert bkg_after.data["billing_status"] == "FULLY_BILLED"
    assert bkg_after.data["payment_status"] == "PAID"

    # 6. Cancelled booking cannot generate invoice
    cancelled_bkg = Booking.objects.create(
        booking_reference="BKG-202612-CANC",
        customer=billing_env["customer"],
        status=BookingStatus.CANCELLED,
        start_datetime=now,
        end_datetime=now + timedelta(days=1),
        guest_count=1,
    )
    canc_inv = client.post(
        reverse("invoice-from-booking"),
        {"booking_id": cancelled_bkg.id},
        format="json",
    )
    assert canc_inv.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_booking_preview_and_conversion_preserve_lines_and_advance(billing_env):
    from apps.bookings.models import BookingItem
    env = billing_env
    now = timezone.now()
    booking = Booking.objects.create(
        customer=env["customer"], booking_reference="BKG-TEST-CONVERT",
        start_datetime=now, end_datetime=now + timedelta(days=1),
    )
    item = BookingItem.objects.create(
        booking=booking, service=env["svc"], description="Cottage",
        quantity=Decimal("2"), unit_price=Decimal("4000"),
        discount_amount=Decimal("100"), start_datetime=now, end_datetime=now + timedelta(days=1),
    )
    client = APIClient()
    client.force_authenticate(user=env["staff"])
    preview = client.get(reverse("invoice-booking-preview"), {"booking_id": booking.id})
    assert preview.status_code == 200
    assert preview.data["items"][0]["booking_item"] == item.id
    response = client.post(reverse("invoice-from-booking"), {"booking_id": booking.id, "booking_item_ids": [item.id]}, format="json")
    assert response.status_code == 201
    assert Decimal(response.data["grand_total"]) == Decimal(preview.data["totals"]["grand_total"])
    assert client.post(reverse("invoice-from-booking"), {"booking_id": booking.id, "booking_item_ids": [item.id]}, format="json").status_code == 400


@pytest.mark.django_db
def test_conditional_supply_requires_manager_reason(billing_env):
    env = billing_env
    env["cfg"].requires_supply_confirmation = True
    env["cfg"].save()
    payload = {
        "customer": env["customer"].id,
        "items": [{"service": env["svc"].id, "description": "Package", "quantity": "1",
                   "unit_price": "4000", "supply_confirmation_reason": "CA reviewed composite basis"}],
    }
    client = APIClient()
    client.force_authenticate(user=env["staff"])
    assert client.post(reverse("invoice-list"), payload, format="json").status_code == 400
    client.force_authenticate(user=env["manager"])
    assert client.post(reverse("invoice-list"), payload, format="json").status_code == 201
    del payload["items"][0]["supply_confirmation_reason"]
    assert client.post(reverse("invoice-list"), payload, format="json").status_code == 400


@pytest.mark.django_db
def test_gst_report_deducts_credit_notes(billing_env):
    from apps.billing.models import Invoice, InvoiceStatus, InvoiceType
    from apps.reports.services import build_gst_report
    day = timezone.localdate()
    for ref, kind, amount in [("TEST-SALE", InvoiceType.TAX_INVOICE, "1000"), ("TEST-CREDIT", InvoiceType.CREDIT_NOTE, "100")]:
        Invoice.objects.create(
            draft_reference=ref, invoice_number=ref, invoice_type=kind,
            financial_year=billing_env["fy"], customer=billing_env["customer"],
            status=InvoiceStatus.ISSUED, invoice_date=day, taxable_amount=Decimal(amount),
            cgst_amount=Decimal(amount) * Decimal(".025"), sgst_amount=Decimal(amount) * Decimal(".025"),
            grand_total=Decimal(amount) * Decimal("1.05"),
        )
    summary = build_gst_report(day, day)["summary"]
    assert Decimal(summary["taxable_sales"]) == Decimal("900")
    assert Decimal(summary["cgst_total"]) == Decimal("22.50")
    assert Decimal(summary["grand_total"]) == Decimal("945")


@pytest.mark.django_db
def test_standalone_invoice_persists_interstate_gst_and_snapshot(billing_env):
    from apps.gst.models import PlaceOfSupplyRule

    cfg = billing_env["cfg"]
    cfg.place_of_supply_rule = PlaceOfSupplyRule.RECIPIENT_LOCATION
    cfg.save(update_fields=["place_of_supply_rule"])
    customer = billing_env["customer"]
    customer.state_code = "29"
    customer.state = "Karnataka"
    customer.gstin = "29ABCDE1234F1Z5"
    customer.save()
    client = APIClient()
    client.force_authenticate(user=billing_env["staff"])
    response = client.post(reverse("invoice-list"), {
        "customer": customer.id,
        "invoice_date": "2026-06-01",
        "items": [{"service": billing_env["svc"].id, "description": "Stay",
                   "quantity": "1", "unit_price": "4000"}],
    }, format="json")
    assert response.status_code == 201, response.data
    assert response.data["place_of_supply_state_code"] == "29"
    assert response.data["place_of_supply_state"] == "Karnataka"
    assert response.data["supply_type"] == "INTER_STATE"
    assert Decimal(response.data["taxable_amount"]) == Decimal("3809.52")
    assert Decimal(response.data["igst_amount"]) == Decimal("190.48")
    assert Decimal(response.data["cgst_amount"]) == 0
    assert Decimal(response.data["grand_total"]) == Decimal("4000.00")
    issued = client.post(reverse("invoice-issue", args=[response.data["id"]]))
    assert issued.status_code == 200
    assert issued.data["tax_snapshot"]["place_of_supply_state_code"] == "29"
    assert issued.data["tax_snapshot"]["supply_type"] == "INTER_STATE"


@pytest.mark.django_db
def test_draft_tax_changes_require_lines_and_explicit_pos_is_saved(billing_env):
    client = APIClient()
    client.force_authenticate(user=billing_env["staff"])
    response = client.post(reverse("invoice-list"), {
        "customer": billing_env["customer"].id,
        "invoice_date": "2026-06-01",
        "place_of_supply_state_code": "29",
        "items": [{"service": billing_env["svc"].id, "description": "Stay",
                   "quantity": "1", "unit_price": "4000"}],
    }, format="json")
    assert response.status_code == 201, response.data
    assert response.data["place_of_supply_state"] == "Karnataka"
    assert Decimal(response.data["igst_amount"]) == Decimal("190.48")
    assert Decimal(response.data["grand_total"]) == Decimal("4000.00")
    patched = client.patch(reverse("invoice-detail", args=[response.data["id"]]),
                           {"place_of_supply_state_code": "27"}, format="json")
    assert patched.status_code == 400


@pytest.mark.django_db
def test_preview_and_invoice_rounding_match(billing_env):
    client = APIClient()
    client.force_authenticate(user=billing_env["staff"])
    line = {"service_category": billing_env["svc"].category_id, "quantity": "1",
            "unit_price": "4000.00", "discount_amount": "0.50"}
    preview = client.post(reverse("gst-calculate"), {
        "invoice_date": "2026-06-01", "items": [line],
    }, format="json")
    assert preview.status_code == 200, preview.data
    invoice = client.post(reverse("invoice-list"), {
        "customer": billing_env["customer"].id, "invoice_date": "2026-06-01",
        "items": [{**line, "description": "Stay"}],
    }, format="json")
    assert invoice.status_code == 201, invoice.data
    assert Decimal(preview.data["summary"]["grand_total"]) == Decimal(invoice.data["grand_total"])
    assert Decimal(preview.data["summary"]["round_off_amount"]) == Decimal(invoice.data["round_off_amount"])


@pytest.mark.django_db
def test_apply_missing_gst_issues_linked_tax_only_note_once(billing_env):
    from apps.billing.models import Invoice, InvoiceItem
    from apps.billing.services import generate_draft_reference, issue_invoice
    from apps.reports.services import build_gst_report

    invoice = Invoice.objects.create(draft_reference=generate_draft_reference(),
        financial_year=billing_env["fy"], customer=billing_env["customer"], invoice_date=date(2026, 6, 1))
    item = InvoiceItem.objects.create(invoice=invoice, service=billing_env["svc"],
        service_category=billing_env["svc"].category, description="Stay", quantity=1,
        unit_price=4000, taxable_value=4000, line_total=4000, is_tax_inclusive=False)
    invoice = issue_invoice(invoice, billing_env["manager"])
    client = APIClient()
    url = reverse("invoice-apply-gst", args=[invoice.id])
    client.force_authenticate(user=billing_env["staff"])
    assert client.get(url).status_code == 403
    client.force_authenticate(user=billing_env["manager"])
    preview = client.get(url)
    assert preview.status_code == 200, preview.data
    row = preview.data["lines"][0]
    assert row["suggested_rule_id"] == billing_env["rule"].id
    payload = {"place_of_supply_state_code": "27", "lines": {str(item.id): billing_env["rule"].id}}
    response = client.post(url, payload, format="json")
    assert response.status_code == 201, response.data
    assert response.data["invoice_type"] == "DEBIT_NOTE"
    assert response.data["status"] == "ISSUED"
    assert response.data["parent_invoice"] == invoice.id
    assert Decimal(response.data["taxable_amount"]) == 0
    assert Decimal(response.data["cgst_amount"]) == 100
    assert Decimal(response.data["sgst_amount"]) == 100
    assert Decimal(response.data["grand_total"]) == 200
    invoice.refresh_from_db()
    assert invoice.grand_total == 4000
    assert invoice.cgst_amount == 0
    assert client.get(reverse("invoice-detail", args=[invoice.id])).data["gst_adjustment_available"] is False
    assert client.post(reverse("invoice-cancel", args=[invoice.id]), {"cancellation_reason": "Test cancellation"}, format="json").status_code == 400
    report = build_gst_report(date(2026, 4, 1), date(2027, 3, 31))
    assert Decimal(report["summary"]["taxable_sales"]) == 4000
    assert Decimal(report["summary"]["cgst_total"]) == 100
    assert not next(row for row in report["invoice_wise_breakdown"] if row["id"] == invoice.id)["gst_review_required"]
    assert client.post(url, payload, format="json").status_code == 400
    assert client.post(reverse("invoice-duplicate", args=[response.data["id"]])).status_code == 400
