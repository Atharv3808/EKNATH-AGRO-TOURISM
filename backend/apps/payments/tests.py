from datetime import date
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from apps.billing.models import Invoice
from apps.billing.services import generate_draft_reference, issue_invoice
from apps.billing.models import InvoiceItem
from apps.core.models import BusinessProfile, FinancialYear
from apps.customers.models import Customer

User = get_user_model()


@pytest.mark.django_db
def test_payments_allocation_duplicate_guard_refund_and_customer_ledger():
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    mgr_role, _ = Role.objects.get_or_create(code=RoleCode.MANAGER, defaults={"name": "Manager"})
    staff = User.objects.create_user(email="pstaff@eknath.in", username="pstaff@eknath.in", password="Password123!", role=staff_role)
    manager = User.objects.create_user(email="pmgr@eknath.in", username="pmgr@eknath.in", password="Password123!", role=mgr_role)

    BusinessProfile.objects.create(business_name="Eknath Agro Tourism", state_code="27")
    fy = FinancialYear.objects.create(code="2026-27", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31), is_active=True)
    customer = Customer.objects.create(name="Rohan Shinde", mobile="9876543211", state="Maharashtra", state_code="27")

    inv = Invoice.objects.create(
        draft_reference=generate_draft_reference(),
        financial_year=fy,
        customer=customer,
        created_by=staff,
    )
    InvoiceItem.objects.create(
        invoice=inv,
        description="Event Hall",
        quantity=Decimal("1.00"),
        unit_price=Decimal("10000.00"),
        taxable_value=Decimal("10000.00"),
        gst_rate=Decimal("18.00"),
        cgst_rate=Decimal("9.00"),
        cgst_amount=Decimal("900.00"),
        sgst_rate=Decimal("9.00"),
        sgst_amount=Decimal("900.00"),
        line_total=Decimal("11800.00"),
    )
    issue_invoice(inv, staff)

    client = APIClient()
    client.force_authenticate(user=staff)

    # Partial payment allocated to invoice
    p1 = client.post(
        reverse("payment-list"),
        {
            "customer": customer.id,
            "payment_type": "PARTIAL",
            "payment_method": "UPI",
            "amount": "5000.00",
            "transaction_id": "UPI-PAY-001",
            "allocations": [{"invoice": inv.id, "allocated_amount": "5000.00"}],
        },
        format="json",
    )
    assert p1.status_code == status.HTTP_201_CREATED
    inv.refresh_from_db()
    assert inv.status == "PARTIALLY_PAID"
    assert inv.balance_due == Decimal("6800.00")

    # Duplicate transaction_id rejected
    p_dup = client.post(
        reverse("payment-list"),
        {
            "customer": customer.id,
            "payment_type": "FINAL",
            "payment_method": "UPI",
            "amount": "6800.00",
            "transaction_id": "UPI-PAY-001",
        },
        format="json",
    )
    assert p_dup.status_code == status.HTTP_400_BAD_REQUEST

    # Receipt PDF works
    pdf_res = client.get(reverse("payment-receipt-pdf", args=[p1.data["id"]]))
    assert pdf_res.status_code == status.HTTP_200_OK
    assert pdf_res.content.startswith(b"%PDF-")

    # Staff cannot record REFUND
    assert (
        client.post(
            reverse("payment-list"),
            {"customer": customer.id, "payment_type": "REFUND", "payment_method": "CASH", "amount": "500.00"},
            format="json",
        ).status_code
        == status.HTTP_400_BAD_REQUEST
    )

    # Manager records final payment -> invoice PAID
    client.force_authenticate(user=manager)
    p2 = client.post(
        reverse("payment-list"),
        {
            "customer": customer.id,
            "payment_type": "FINAL",
            "payment_method": "CASH",
            "amount": "6800.00",
            "allocations": [{"invoice": inv.id, "allocated_amount": "6800.00"}],
        },
        format="json",
    )
    assert p2.status_code == status.HTTP_201_CREATED
    inv.refresh_from_db()
    assert inv.status == "PAID"
    assert inv.balance_due == Decimal("0.00")

    # Customer ledger & daily collections
    ledger_res = client.get(reverse("customer-ledger", args=[customer.id]))
    assert ledger_res.status_code == status.HTTP_200_OK
    assert Decimal(ledger_res.data["outstanding_balance"]) == Decimal("0.00")
    assert client.get(reverse("payment-daily-collections")).status_code == status.HTTP_200_OK
