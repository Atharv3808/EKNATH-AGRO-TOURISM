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


@pytest.mark.django_db
def test_gst_report_merges_category_sources_and_flags_missing_rules():
    from apps.billing.models import InvoiceStatus
    from apps.catalog.models import Service, ServiceCategory
    from apps.reports.services import build_gst_report

    fy = FinancialYear.objects.create(code="2026-27", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31), is_active=True)
    customer = Customer.objects.create(name="Report test", mobile="9876543222")
    category = ServiceCategory.objects.create(code="COTTAGE", name="Cottage")
    service = Service.objects.create(code="STAY", name="Stay", category=category, base_price=4000)
    invoice = Invoice.objects.create(draft_reference=generate_draft_reference(), financial_year=fy,
        customer=customer, status=InvoiceStatus.ISSUED, invoice_date=date(2026, 12, 18))
    for direct_category in (None, category):
        InvoiceItem.objects.create(invoice=invoice, service=service, service_category=direct_category,
            description="Stay", quantity=1, unit_price=4000, taxable_value=4000, line_total=4000)
    report = build_gst_report(date(2026, 12, 1), date(2026, 12, 31))
    assert len(report["category_wise_gst"]) == 1
    assert report["category_wise_gst"][0]["category"] == "Cottage"
    assert Decimal(report["category_wise_gst"][0]["taxable_value"]) == 8000
    assert report["invoice_wise_breakdown"][0]["gst_review_required"] is True
    filtered = build_gst_report(date(2026, 12, 1), date(2026, 12, 31), category_id=category.id)
    assert filtered["invoice_wise_breakdown"][0]["gst_review_required"] is True
    assert filtered["invoice_wise_breakdown"][0]["place_of_supply_state_code"] == "27"

    invoice.items.update(is_tax_overridden=True)
    report = build_gst_report(date(2026, 12, 1), date(2026, 12, 31))
    assert report["invoice_wise_breakdown"][0]["gst_review_required"] is False


@pytest.mark.django_db
def test_calendar_report_filters_and_credit_notes():
    from apps.billing.models import InvoiceStatus, InvoiceType
    from apps.catalog.models import Service, ServiceCategory
    from apps.reports.services import build_calendar_report

    fy = FinancialYear.objects.create(code="2026-27", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31), is_active=True)
    cust = Customer.objects.create(name="Cal Guest", mobile="9876543223", state="Maharashtra", state_code="27")
    cat = ServiceCategory.objects.create(code="CAL_CAT", name="Calendar Cat")
    svc = Service.objects.create(code="CAL_SVC", name="Cal Service", category=cat, base_price=1000)
    day = date(2026, 12, 15)

    paid_inv = Invoice.objects.create(
        draft_reference="CAL-PAID", invoice_number="CAL-PAID", financial_year=fy, customer=cust,
        status=InvoiceStatus.PAID, invoice_date=day, taxable_amount=Decimal("1000.00"),
        cgst_amount=Decimal("25.00"), sgst_amount=Decimal("25.00"), grand_total=Decimal("1050.00"),
        paid_amount=Decimal("1050.00"), balance_due=Decimal("0.00"),
    )
    InvoiceItem.objects.create(
        invoice=paid_inv, service=svc, description="Paid Stay", quantity=1, unit_price=1000,
        taxable_value=1000, gst_rate=5, cgst_amount=25, sgst_amount=25, line_total=1050,
    )
    Invoice.objects.create(
        draft_reference="CAL-DRAFT", financial_year=fy, customer=cust,
        status=InvoiceStatus.DRAFT, invoice_date=day, taxable_amount=Decimal("5000.00"),
        grand_total=Decimal("5000.00"), balance_due=Decimal("5000.00"),
    )
    Invoice.objects.create(
        draft_reference="CAL-CN", invoice_number="CAL-CN", invoice_type=InvoiceType.CREDIT_NOTE,
        financial_year=fy, customer=cust, status=InvoiceStatus.ISSUED, invoice_date=day,
        taxable_amount=Decimal("200.00"), cgst_amount=Decimal("5.00"), sgst_amount=Decimal("5.00"),
        grand_total=Decimal("210.00"), balance_due=Decimal("210.00"),
    )

    rep = build_calendar_report("daily", day)
    assert rep["selected_day_summary"]["invoice_count"] == 2
    assert Decimal(rep["selected_day_summary"]["total_sales"]) == Decimal("840.00")
    assert Decimal(rep["selected_day_summary"]["total_gst"]) == Decimal("40.00")

    # payment_status filter must not crash and must filter accurately
    paid_only = build_calendar_report("daily", day, payment_status="PAID", service_category=cat.id)
    assert paid_only["selected_day_summary"]["invoice_count"] == 1
    assert Decimal(paid_only["selected_day_summary"]["total_sales"]) == Decimal("1050.00")
    assert paid_only["selected_day_summary"]["payment_status"] == "PAID"

    unpaid_only = build_calendar_report("daily", day, payment_status="UNPAID")
    assert unpaid_only["selected_day_summary"]["invoice_count"] == 1


@pytest.mark.django_db
def test_reports_and_dashboard_deduct_credit_notes_and_expose_total_gst():
    from apps.billing.models import InvoiceStatus, InvoiceType
    from apps.reports.services import build_financial_report, build_gst_report, build_operational_report

    acc_role, _ = Role.objects.get_or_create(code=RoleCode.ACCOUNTANT, defaults={"name": "Accountant"})
    acc = User.objects.create_user(email="cnacc@eknath.in", username="cnacc@eknath.in", password="Password123!", role=acc_role)
    fy = FinancialYear.objects.create(code="2026-27", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31), is_active=True)
    cust = Customer.objects.create(name="CN Guest", mobile="9876543224", state="Maharashtra", state_code="27")
    today = date.today()

    sale = Invoice.objects.create(
        draft_reference="FIN-SALE", invoice_number="FIN-SALE", financial_year=fy, customer=cust,
        status=InvoiceStatus.ISSUED, invoice_date=today, taxable_amount=Decimal("2000.00"),
        cgst_amount=Decimal("50.00"), sgst_amount=Decimal("50.00"), grand_total=Decimal("2100.00"),
        balance_due=Decimal("2100.00"),
    )
    InvoiceItem.objects.create(invoice=sale, description="Stay", quantity=1, unit_price=2000, taxable_value=2000, gst_rate=5, cgst_amount=50, sgst_amount=50, line_total=2100)
    cn = Invoice.objects.create(
        draft_reference="FIN-CN", invoice_number="FIN-CN", invoice_type=InvoiceType.CREDIT_NOTE,
        financial_year=fy, customer=cust, status=InvoiceStatus.ISSUED, invoice_date=today,
        taxable_amount=Decimal("500.00"), cgst_amount=Decimal("12.50"), sgst_amount=Decimal("12.50"),
        grand_total=Decimal("525.00"), balance_due=Decimal("525.00"),
    )
    InvoiceItem.objects.create(invoice=cn, description="Credit", quantity=1, unit_price=500, taxable_value=500, gst_rate=5, cgst_amount=12.5, sgst_amount=12.5, line_total=525)
    Expense.objects.create(expense_reference="EXP-CN-1", expense_date=today, description="Misc", amount=Decimal("300.00"), gst_amount=Decimal("0.00"))

    fin = build_financial_report(today, today)
    assert Decimal(fin["summary"]["invoiced_taxable_revenue"]) == Decimal("1500.00")
    assert Decimal(fin["summary"]["invoiced_grand_revenue"]) == Decimal("1575.00")
    assert Decimal(fin["summary"]["estimated_operating_surplus"]) == Decimal("1200.00")

    gst = build_gst_report(today, today)
    assert Decimal(gst["summary"]["total_gst"]) == Decimal("75.00")

    ops = build_operational_report(today, today)
    assert Decimal(ops["service_wise_revenue"][0]["total_revenue"]) == Decimal("1575.00")

    client = APIClient()
    client.force_authenticate(user=acc)
    dash = client.get(reverse("dashboard-summary"), {"range": "today"})
    assert dash.status_code == status.HTTP_200_OK
    assert Decimal(dash.data["kpis"]["period_invoiced_revenue"]) == Decimal("1575.00")
    assert Decimal(dash.data["kpis"]["estimated_operating_surplus"]) == Decimal("1200.00")
    assert Decimal(dash.data["kpis"]["pending_customer_payments"]) == Decimal("1575.00")

    # Reversed custom date range must return 400
    bad_range = client.get(reverse("report-gst"), {"range": "custom", "date_from": "2026-12-31", "date_to": "2026-12-01"})
    assert bad_range.status_code == status.HTTP_400_BAD_REQUEST
