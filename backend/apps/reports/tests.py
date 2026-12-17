from datetime import date
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from apps.billing.models import Invoice, InvoiceItem
from apps.billing.services import generate_draft_reference, issue_invoice
from apps.core.models import BusinessProfile, FinancialYear
from apps.customers.models import Customer
from apps.expenses.models import Expense
from apps.payments.models import Payment, PaymentMethod, PaymentType

User = get_user_model()


@pytest.mark.django_db
def test_reports_financial_gst_operational_exports_and_rbac():
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    acc_role, _ = Role.objects.get_or_create(code=RoleCode.ACCOUNTANT, defaults={"name": "Accountant"})
    staff = User.objects.create_user(email="rstaff@eknath.in", username="rstaff@eknath.in", password="Password123!", role=staff_role)
    acc = User.objects.create_user(email="racc@eknath.in", username="racc@eknath.in", password="Password123!", role=acc_role)

    BusinessProfile.objects.create(business_name="Eknath Agro Tourism", state_code="27")
    fy = FinancialYear.objects.create(code="2026-27", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31), is_active=True)
    cust = Customer.objects.create(name="Meera Joshi", mobile="9876543222", state="Maharashtra", state_code="27")

    inv = Invoice.objects.create(draft_reference=generate_draft_reference(), financial_year=fy, customer=cust)
    InvoiceItem.objects.create(
        invoice=inv,
        description="Cottage",
        sac_code="996311",
        quantity=Decimal("1.00"),
        unit_price=Decimal("4000.00"),
        taxable_value=Decimal("4000.00"),
        gst_rate=Decimal("5.00"),
        cgst_rate=Decimal("2.50"),
        cgst_amount=Decimal("100.00"),
        sgst_rate=Decimal("2.50"),
        sgst_amount=Decimal("100.00"),
        line_total=Decimal("4200.00"),
    )
    issue_invoice(inv, acc)

    Payment.objects.create(
        payment_reference="PAY-202612-0001",
        customer=cust,
        payment_type=PaymentType.ADVANCE,
        payment_method=PaymentMethod.UPI,
        amount=Decimal("2000.00"),
    )
    Expense.objects.create(
        expense_reference="EXP-202612-0001",
        description="Groceries",
        amount=Decimal("1000.00"),
        gst_amount=Decimal("50.00"),
        is_itc_eligible=False,
    )

    client = APIClient()

    # Staff can view dashboard summary, but NOT financial/GST/operational reports
    client.force_authenticate(user=staff)
    assert client.get(reverse("dashboard-summary")).status_code == status.HTTP_200_OK
    assert client.get(reverse("report-financial")).status_code == status.HTTP_403_FORBIDDEN
    assert client.get(reverse("report-gst")).status_code == status.HTTP_403_FORBIDDEN

    # Accountant can view all reports & exports
    client.force_authenticate(user=acc)
    fin = client.get(reverse("report-financial"))
    assert fin.status_code == status.HTTP_200_OK
    assert Decimal(fin.data["summary"]["invoiced_grand_revenue"]) == Decimal("4200.00")
    assert Decimal(fin.data["summary"]["net_cash_collections"]) == Decimal("2000.00")

    gst = client.get(reverse("report-gst"))
    assert gst.status_code == status.HTTP_200_OK
    assert Decimal(gst.data["summary"]["taxable_sales"]) == Decimal("4000.00")
    assert Decimal(gst.data["summary"]["eligible_itc_claimed"]) == Decimal("0.00")
    assert Decimal(gst.data["summary"]["total_input_gst_recorded"]) == Decimal("50.00")

    ops = client.get(reverse("report-operational"))
    assert ops.status_code == status.HTTP_200_OK

    # Exports: CSV, XLSX, PDF
    csv_res = client.get(reverse("report-export"), {"type": "gst", "export_format": "csv"})
    assert csv_res.status_code == status.HTTP_200_OK
    assert b"996311" in csv_res.content

    xlsx_res = client.get(reverse("report-export"), {"type": "financial", "export_format": "xlsx"})
    assert xlsx_res.status_code == status.HTTP_200_OK
    assert xlsx_res.content.startswith(b"PK")

    pdf_res = client.get(reverse("report-export"), {"type": "operational", "export_format": "pdf"})
    assert pdf_res.status_code == status.HTTP_200_OK
    assert pdf_res.content.startswith(b"%PDF-")
