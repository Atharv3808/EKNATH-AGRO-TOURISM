import csv
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO

from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate, TruncMonth
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.billing.models import Invoice, InvoiceItem, InvoiceStatus
from apps.bookings.models import Booking
from apps.catalog.models import OccupancyStatus, Resource
from apps.expenses.models import Expense
from apps.payments.models import Payment, PaymentType


def build_financial_report(start_date: date, end_date: date) -> dict:
    valid_invoices = Invoice.objects.filter(
        deleted_at__isnull=True,
        invoice_date__range=[start_date, end_date],
    ).exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])

    invoiced_totals = valid_invoices.aggregate(
        taxable=Sum("taxable_amount"),
        grand=Sum("grand_total"),
        outstanding=Sum("balance_due"),
    )
    invoiced_revenue = invoiced_totals["grand"] or Decimal("0.00")
    taxable_revenue = invoiced_totals["taxable"] or Decimal("0.00")
    outstanding_receivables = (
        Invoice.objects.filter(deleted_at__isnull=True)
        .exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
        .aggregate(total=Sum("balance_due"))["total"]
        or Decimal("0.00")
    )

    payments_qs = Payment.objects.filter(payment_date__date__range=[start_date, end_date])
    gross_collections = (
        payments_qs.exclude(payment_type=PaymentType.REFUND).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    refunds = (
        payments_qs.filter(payment_type=PaymentType.REFUND).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    net_cash_collections = Decimal(gross_collections) - Decimal(refunds)

    expenses_total = (
        Expense.objects.filter(
            deleted_at__isnull=True, expense_date__range=[start_date, end_date]
        ).aggregate(total=Sum(F("amount") + F("gst_amount")))["total"]
        or Decimal("0.00")
    )

    daily_revenue = [
        {"date": str(r["invoice_date"]), "invoiced_total": str(r["total"])}
        for r in valid_invoices.values("invoice_date")
        .annotate(total=Sum("grand_total"))
        .order_by("invoice_date")
    ]
    monthly_revenue = [
        {
            "month": f"{r['invoice_date__year']:04d}-{r['invoice_date__month']:02d}",
            "invoiced_total": str(r["total"]),
        }
        for r in valid_invoices.values("invoice_date__year", "invoice_date__month")
        .annotate(total=Sum("grand_total"))
        .order_by("invoice_date__year", "invoice_date__month")
    ]
    collection_summary = [
        {"payment_method": r["payment_method"], "total": str(r["total"])}
        for r in payments_qs.exclude(payment_type=PaymentType.REFUND)
        .values("payment_method")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    ]

    return {
        "period": {"start_date": str(start_date), "end_date": str(end_date)},
        "accounting_note": (
            "Cash collections, invoiced revenue, and estimated operating surplus are reported separately. "
            "Estimated operating surplus is not statutory accounting profit."
        ),
        "summary": {
            "invoiced_taxable_revenue": str(taxable_revenue),
            "invoiced_grand_revenue": str(invoiced_revenue),
            "gross_cash_collections": str(gross_collections),
            "refunds": str(refunds),
            "net_cash_collections": str(net_cash_collections),
            "total_expenses": str(expenses_total),
            "estimated_operating_surplus": str(Decimal(taxable_revenue) - Decimal(expenses_total)),
            "outstanding_receivables": str(outstanding_receivables),
        },
        "daily_revenue": daily_revenue,
        "monthly_revenue": monthly_revenue,
        "collection_summary": collection_summary,
    }


def build_gst_report(start_date: date, end_date: date) -> dict:
    valid_invoices = Invoice.objects.filter(
        deleted_at__isnull=True,
        invoice_date__range=[start_date, end_date],
    ).exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])

    totals = valid_invoices.aggregate(
        taxable=Sum("taxable_amount"),
        cgst=Sum("cgst_amount"),
        sgst=Sum("sgst_amount"),
        igst=Sum("igst_amount"),
        grand=Sum("grand_total"),
    )

    items_qs = InvoiceItem.objects.filter(invoice__in=valid_invoices)

    hsn_sac_summary = [
        {
            "sac_code": r["sac_code"] or "UNSPECIFIED",
            "quantity": str(r["qty"]),
            "taxable_value": str(r["taxable"]),
            "cgst_amount": str(r["cgst"]),
            "sgst_amount": str(r["sgst"]),
            "igst_amount": str(r["igst"]),
            "total": str(r["total"]),
        }
        for r in items_qs.values("sac_code")
        .annotate(
            qty=Sum("quantity"),
            taxable=Sum("taxable_value"),
            cgst=Sum("cgst_amount"),
            sgst=Sum("sgst_amount"),
            igst=Sum("igst_amount"),
            total=Sum("line_total"),
        )
        .order_by("sac_code")
    ]

    rate_wise_sales = [
        {
            "gst_rate": str(r["gst_rate"]),
            "taxable_value": str(r["taxable"]),
            "cgst_amount": str(r["cgst"]),
            "sgst_amount": str(r["sgst"]),
            "igst_amount": str(r["igst"]),
            "total": str(r["total"]),
        }
        for r in items_qs.values("gst_rate")
        .annotate(
            taxable=Sum("taxable_value"),
            cgst=Sum("cgst_amount"),
            sgst=Sum("sgst_amount"),
            igst=Sum("igst_amount"),
            total=Sum("line_total"),
        )
        .order_by("gst_rate")
    ]

    expenses_qs = Expense.objects.filter(
        deleted_at__isnull=True, expense_date__range=[start_date, end_date]
    )
    total_input_gst = expenses_qs.aggregate(total=Sum("gst_amount"))["total"] or Decimal("0.00")
    eligible_itc = (
        expenses_qs.filter(is_itc_eligible=True).aggregate(total=Sum("gst_amount"))["total"]
        or Decimal("0.00")
    )

    category_wise_gst = [
        {
            "category": r["service_category__name"] or r["service__category__name"] or "Uncategorized",
            "taxable_value": str(r["taxable"]),
            "cgst_amount": str(r["cgst"]),
            "sgst_amount": str(r["sgst"]),
            "igst_amount": str(r["igst"]),
            "total_gst": str(r["cgst"] + r["sgst"] + r["igst"]),
        }
        for r in items_qs.values("service_category__name", "service__category__name")
        .annotate(
            taxable=Sum("taxable_value"),
            cgst=Sum("cgst_amount"),
            sgst=Sum("sgst_amount"),
            igst=Sum("igst_amount"),
        )
        .order_by("-taxable")
    ]

    monthly_gst_summary = [
        {
            "month": f"{r['invoice_date__year']:04d}-{r['invoice_date__month']:02d}",
            "taxable_sales": str(r["taxable"]),
            "cgst": str(r["cgst"]),
            "sgst": str(r["sgst"]),
            "igst": str(r["igst"]),
            "grand_total": str(r["grand"]),
        }
        for r in valid_invoices.values("invoice_date__year", "invoice_date__month")
        .annotate(
            taxable=Sum("taxable_amount"),
            cgst=Sum("cgst_amount"),
            sgst=Sum("sgst_amount"),
            igst=Sum("igst_amount"),
            grand=Sum("grand_total"),
        )
        .order_by("invoice_date__year", "invoice_date__month")
    ]

    date_wise_tax_report = [
        {
            "date": str(r["invoice_date"]),
            "taxable_sales": str(r["taxable"]),
            "cgst": str(r["cgst"]),
            "sgst": str(r["sgst"]),
            "igst": str(r["igst"]),
            "grand_total": str(r["grand"]),
        }
        for r in valid_invoices.values("invoice_date")
        .annotate(
            taxable=Sum("taxable_amount"),
            cgst=Sum("cgst_amount"),
            sgst=Sum("sgst_amount"),
            igst=Sum("igst_amount"),
            grand=Sum("grand_total"),
        )
        .order_by("invoice_date")
    ]

    invoice_wise_breakdown = [
        {
            "id": inv.id,
            "invoice_number": inv.invoice_number,
            "invoice_type": inv.invoice_type,
            "invoice_date": str(inv.invoice_date),
            "customer_name": inv.customer.name,
            "customer_gstin": inv.customer.gstin or "",
            "taxable_amount": str(inv.taxable_amount),
            "cgst_amount": str(inv.cgst_amount),
            "sgst_amount": str(inv.sgst_amount),
            "igst_amount": str(inv.igst_amount),
            "grand_total": str(inv.grand_total),
            "status": inv.status,
        }
        for inv in valid_invoices.select_related("customer").order_by("-invoice_date", "-id")[:100]
    ]

    return {
        "period": {"start_date": str(start_date), "end_date": str(end_date)},
        "summary": {
            "taxable_sales": str(totals["taxable"] or Decimal("0.00")),
            "cgst_total": str(totals["cgst"] or Decimal("0.00")),
            "sgst_total": str(totals["sgst"] or Decimal("0.00")),
            "igst_total": str(totals["igst"] or Decimal("0.00")),
            "grand_total": str(totals["grand"] or Decimal("0.00")),
            "total_input_gst_recorded": str(total_input_gst),
            "eligible_itc_claimed": str(eligible_itc),
        },
        "hsn_sac_summary": hsn_sac_summary,
        "rate_wise_sales": rate_wise_sales,
        "category_wise_gst": category_wise_gst,
        "monthly_gst_summary": monthly_gst_summary,
        "date_wise_tax_report": date_wise_tax_report,
        "invoice_wise_breakdown": invoice_wise_breakdown,
    }


def build_operational_report(start_date: date, end_date: date) -> dict:
    bookings_qs = Booking.objects.filter(
        deleted_at__isnull=True, booking_date__range=[start_date, end_date]
    )
    booking_by_status = list(bookings_qs.values("status").annotate(count=Count("id")).order_by("status"))
    booking_by_kind = list(
        bookings_qs.values("booking_kind").annotate(count=Count("id")).order_by("booking_kind")
    )

    resources = Resource.objects.filter(is_active=True)
    occupancy = {
        "total_resources": resources.count(),
        "available": resources.filter(occupancy_status=OccupancyStatus.AVAILABLE).count(),
        "occupied": resources.filter(occupancy_status=OccupancyStatus.OCCUPIED).count(),
        "maintenance": resources.filter(occupancy_status=OccupancyStatus.MAINTENANCE).count(),
    }

    valid_invoices = Invoice.objects.filter(
        deleted_at__isnull=True,
        invoice_date__range=[start_date, end_date],
    ).exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])

    service_wise_revenue = [
        {
            "service": r["service__name"] or "Custom / Unlinked",
            "quantity": str(r["qty"]),
            "taxable_revenue": str(r["taxable"]),
            "total_revenue": str(r["total"]),
        }
        for r in InvoiceItem.objects.filter(invoice__in=valid_invoices)
        .values("service__name")
        .annotate(qty=Sum("quantity"), taxable=Sum("taxable_value"), total=Sum("line_total"))
        .order_by("-total")
    ]

    customer_summary = [
        {
            "customer_id": r["customer__id"],
            "customer_name": r["customer__name"],
            "invoice_count": r["cnt"],
            "total_invoiced": str(r["total"]),
            "balance_due": str(r["due"]),
        }
        for r in valid_invoices.values("customer__id", "customer__name")
        .annotate(cnt=Count("id"), total=Sum("grand_total"), due=Sum("balance_due"))
        .order_by("-total")[:20]
    ]

    vendor_summary = [
        {
            "vendor_id": r["vendor__id"],
            "vendor_name": r["vendor__name"] or "Unassigned",
            "expense_count": r["cnt"],
            "total_billed": str(r["total"]),
        }
        for r in Expense.objects.filter(
            deleted_at__isnull=True, expense_date__range=[start_date, end_date]
        )
        .values("vendor__id", "vendor__name")
        .annotate(cnt=Count("id"), total=Sum(F("amount") + F("gst_amount")))
        .order_by("-total")[:20]
    ]

    return {
        "period": {"start_date": str(start_date), "end_date": str(end_date)},
        "bookings": {"by_status": booking_by_status, "by_kind": booking_by_kind},
        "occupancy": occupancy,
        "service_wise_revenue": service_wise_revenue,
        "customer_summary": customer_summary,
        "vendor_summary": vendor_summary,
    }


def export_report_csv(headers: list[str], rows: list[list]) -> bytes:
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def export_report_xlsx(title: str, headers: list[str], rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append(headers)
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_report_pdf(title: str, headers: list[str], rows: list[list]) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), rightMargin=12 * mm, leftMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b><font size='13' color='#1B4332'>Eknath Agro Tourism - {title}</font></b>", styles["Normal"]),
        Spacer(1, 4 * mm),
    ]
    data = [headers] + [[str(c) for c in r] for r in rows]
    tbl = Table(data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B4332")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    return buf.getvalue()
