import csv
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO

from django.db.models import Case, Count, DecimalField, F, Q, Sum, Value, When
from django.db.models.functions import Coalesce, NullIf, TruncDate, TruncMonth
from django.utils import timezone
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.billing.models import Invoice, InvoiceItem, InvoiceStatus, InvoiceType
from apps.bookings.models import Booking
from apps.catalog.models import OccupancyStatus, Resource
from apps.expenses.models import Expense
from apps.payments.models import Payment, PaymentType


def build_financial_report(start_date: date, end_date: date) -> dict:
    valid_invoices = Invoice.objects.filter(
        deleted_at__isnull=True,
        invoice_date__range=[start_date, end_date],
    ).exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED]).annotate(
        signed_taxable=signed_invoice_amount("taxable_amount"),
        signed_grand=signed_invoice_amount("grand_total"),
        signed_due=signed_invoice_amount("balance_due"),
    )

    invoiced_totals = valid_invoices.aggregate(
        taxable=Sum("signed_taxable"),
        grand=Sum("signed_grand"),
        outstanding=Sum("signed_due"),
    )
    invoiced_revenue = invoiced_totals["grand"] or Decimal("0.00")
    taxable_revenue = invoiced_totals["taxable"] or Decimal("0.00")
    outstanding_receivables = (
        Invoice.objects.filter(deleted_at__isnull=True)
        .exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
        .annotate(signed_due=signed_invoice_amount("balance_due"))
        .aggregate(total=Sum("signed_due"))["total"]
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
        .annotate(total=Sum("signed_grand"))
        .order_by("invoice_date")
    ]
    monthly_revenue = [
        {
            "month": f"{r['invoice_date__year']:04d}-{r['invoice_date__month']:02d}",
            "invoiced_total": str(r["total"]),
        }
        for r in valid_invoices.values("invoice_date__year", "invoice_date__month")
        .annotate(total=Sum("signed_grand"))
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


def _fmt_money(val) -> str:
    return f"{(val if val is not None else Decimal('0.00')):.2f}"


def signed_invoice_amount(field, *, item=False):
    kind = "invoice__invoice_type" if item else "invoice_type"
    return Case(
        When(**{kind: InvoiceType.CREDIT_NOTE}, then=-F(field)),
        default=F(field), output_field=DecimalField(max_digits=18, decimal_places=2),
    )


def build_gst_report(start_date: date, end_date: date, *, category_id=None, gst_rate=None) -> dict:
    valid_invoices = Invoice.objects.filter(
        deleted_at__isnull=True,
        invoice_date__range=[start_date, end_date],
    ).exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])

    fields = ("taxable_amount", "cgst_amount", "sgst_amount", "igst_amount", "grand_total")
    valid_invoices = valid_invoices.annotate(**{
        f"signed_{field}": signed_invoice_amount(field) for field in fields
    })
    totals = valid_invoices.aggregate(
        taxable=Sum("signed_taxable_amount"),
        cgst=Sum("signed_cgst_amount"),
        sgst=Sum("signed_sgst_amount"),
        igst=Sum("signed_igst_amount"),
        grand=Sum("signed_grand_total"),
    )

    items_qs = InvoiceItem.objects.filter(invoice__in=valid_invoices).annotate(**{
        f"signed_{field}": signed_invoice_amount(field, item=True)
        for field in ("quantity", "taxable_value", "cgst_amount", "sgst_amount", "igst_amount", "line_total")
    })

    if category_id is not None:
        items_qs = items_qs.filter(Q(service_category_id=category_id) |
            Q(service_category__isnull=True, service__category_id=category_id))
    if gst_rate is not None:
        items_qs = items_qs.filter(gst_rate=gst_rate)
    filtered = category_id is not None or gst_rate is not None
    if filtered:
        # Filtered totals use line amounts, before invoice-level rounding.
        totals = items_qs.aggregate(
            taxable=Sum("signed_taxable_value"), cgst=Sum("signed_cgst_amount"),
            sgst=Sum("signed_sgst_amount"), igst=Sum("signed_igst_amount"),
            grand=Sum("signed_line_total"),
        )

    hsn_sac_summary = [
        {
            "sac_code": r["sac_code"] or "UNSPECIFIED",
            "quantity": _fmt_money(r["qty"]),
            "taxable_value": _fmt_money(r["taxable"]),
            "cgst_amount": _fmt_money(r["cgst"]),
            "sgst_amount": _fmt_money(r["sgst"]),
            "igst_amount": _fmt_money(r["igst"]),
            "total": _fmt_money(r["total"]),
        }
        for r in items_qs.values("sac_code")
        .annotate(
            qty=Sum("signed_quantity"),
            taxable=Sum("signed_taxable_value"),
            cgst=Sum("signed_cgst_amount"),
            sgst=Sum("signed_sgst_amount"),
            igst=Sum("signed_igst_amount"),
            total=Sum("signed_line_total"),
        )
        .order_by("sac_code")
    ]

    rate_wise_sales = [
        {
            "gst_rate": _fmt_money(r["gst_rate"]),
            "taxable_value": _fmt_money(r["taxable"]),
            "cgst_amount": _fmt_money(r["cgst"]),
            "sgst_amount": _fmt_money(r["sgst"]),
            "igst_amount": _fmt_money(r["igst"]),
            "total": _fmt_money(r["total"]),
        }
        for r in items_qs.values("gst_rate")
        .annotate(
            taxable=Sum("signed_taxable_value"),
            cgst=Sum("signed_cgst_amount"),
            sgst=Sum("signed_sgst_amount"),
            igst=Sum("signed_igst_amount"),
            total=Sum("signed_line_total"),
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

    # Older lines may store the category directly or only through the service.
    # Group by the resolved category so the two representations share a row.
    category_wise_gst = [
        {
            "category": r["category_name"],
            "taxable_value": _fmt_money(r["taxable"]),
            "cgst_amount": _fmt_money(r["cgst"]),
            "sgst_amount": _fmt_money(r["sgst"]),
            "igst_amount": _fmt_money(r["igst"]),
            "total_gst": _fmt_money(r["cgst"] + r["sgst"] + r["igst"]),
        }
        for r in items_qs.order_by().values(category_name=Coalesce(
            NullIf("service_category__name", Value("")),
            NullIf("service__category__name", Value("")),
            Value("Uncategorized"),
        )).annotate(
            taxable=Sum("signed_taxable_value"),
            cgst=Sum("signed_cgst_amount"),
            sgst=Sum("signed_sgst_amount"),
            igst=Sum("signed_igst_amount"),
        ).order_by("-taxable", "category_name")
    ]

    # A positive taxable line with no saved rule or override needs review.
    # A recorded zero-rated or exempt rule is deliberately excluded.
    adjusted_items = InvoiceItem.objects.filter(tax_adjustment_for__isnull=False).exclude(
        invoice__status=InvoiceStatus.CANCELLED,
    ).values("tax_adjustment_for_id")
    review_invoice_ids = set(items_qs.filter(
        taxable_value__gt=0, gst_rate=0, gst_rule_version__isnull=True,
        is_tax_overridden=False,
    ).exclude(id__in=adjusted_items).values_list("invoice_id", flat=True).distinct())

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
            taxable=Sum("signed_taxable_amount"),
            cgst=Sum("signed_cgst_amount"),
            sgst=Sum("signed_sgst_amount"),
            igst=Sum("signed_igst_amount"),
            grand=Sum("signed_grand_total"),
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
            taxable=Sum("signed_taxable_amount"),
            cgst=Sum("signed_cgst_amount"),
            sgst=Sum("signed_sgst_amount"),
            igst=Sum("signed_igst_amount"),
            grand=Sum("signed_grand_total"),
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
            "taxable_amount": str(-inv.taxable_amount if inv.invoice_type == InvoiceType.CREDIT_NOTE else inv.taxable_amount),
            "cgst_amount": str(-inv.cgst_amount if inv.invoice_type == InvoiceType.CREDIT_NOTE else inv.cgst_amount),
            "sgst_amount": str(-inv.sgst_amount if inv.invoice_type == InvoiceType.CREDIT_NOTE else inv.sgst_amount),
            "igst_amount": str(-inv.igst_amount if inv.invoice_type == InvoiceType.CREDIT_NOTE else inv.igst_amount),
            "grand_total": str(-inv.grand_total if inv.invoice_type == InvoiceType.CREDIT_NOTE else inv.grand_total),
            "status": inv.status,
            "gst_review_required": inv.id in review_invoice_ids,
            "place_of_supply_state_code": inv.place_of_supply_state_code,
        }
        for inv in valid_invoices.select_related("customer").order_by("-invoice_date", "-id")[:100]
    ]

    if filtered:
        date_wise_tax_report = [
            {"date": str(r["invoice__invoice_date"]), "taxable_sales": str(r["taxable"]),
             "cgst": str(r["cgst"]), "sgst": str(r["sgst"]), "igst": str(r["igst"]),
             "grand_total": str(r["grand"])}
            for r in items_qs.values("invoice__invoice_date").annotate(
                taxable=Sum("signed_taxable_value"), cgst=Sum("signed_cgst_amount"),
                sgst=Sum("signed_sgst_amount"), igst=Sum("signed_igst_amount"),
                grand=Sum("signed_line_total")).order_by("invoice__invoice_date")
        ]
        monthly_gst_summary = [
            {"month": f"{r['invoice__invoice_date__year']:04d}-{r['invoice__invoice_date__month']:02d}",
             "taxable_sales": str(r["taxable"]), "cgst": str(r["cgst"]), "sgst": str(r["sgst"]),
             "igst": str(r["igst"]), "grand_total": str(r["grand"])}
            for r in items_qs.values("invoice__invoice_date__year", "invoice__invoice_date__month").annotate(
                taxable=Sum("signed_taxable_value"), cgst=Sum("signed_cgst_amount"),
                sgst=Sum("signed_sgst_amount"), igst=Sum("signed_igst_amount"),
                grand=Sum("signed_line_total")).order_by("invoice__invoice_date__year", "invoice__invoice_date__month")
        ]
        invoice_wise_breakdown = [
            {"id": r["invoice_id"], "invoice_number": r["invoice__invoice_number"],
             "invoice_type": r["invoice__invoice_type"], "invoice_date": str(r["invoice__invoice_date"]),
             "customer_name": r["invoice__customer__name"], "customer_gstin": r["invoice__customer__gstin"],
             "taxable_amount": str(r["taxable"]), "cgst_amount": str(r["cgst"]),
             "sgst_amount": str(r["sgst"]), "igst_amount": str(r["igst"]), "grand_total": str(r["grand"]),
             "status": r["invoice__status"], "gst_review_required": r["invoice_id"] in review_invoice_ids,
             "place_of_supply_state_code": r["invoice__place_of_supply_state_code"]}
            for r in items_qs.values("invoice_id", "invoice__invoice_number", "invoice__invoice_type",
                "invoice__invoice_date", "invoice__customer__name", "invoice__customer__gstin", "invoice__status",
                "invoice__place_of_supply_state_code")
            .annotate(taxable=Sum("signed_taxable_value"), cgst=Sum("signed_cgst_amount"),
                sgst=Sum("signed_sgst_amount"), igst=Sum("signed_igst_amount"), grand=Sum("signed_line_total"))
            .order_by("-invoice__invoice_date", "-invoice_id")[:100]
        ]

    cgst_val = totals["cgst"] or Decimal("0.00")
    sgst_val = totals["sgst"] or Decimal("0.00")
    igst_val = totals["igst"] or Decimal("0.00")
    total_invoices = (
        items_qs.values("invoice_id").distinct().count()
        if filtered
        else valid_invoices.count()
    )
    service_wise_gst = [
        {
            "service": r["service_name"],
            "item_code": r["resolved_item_code"] or "—",
            "sac_code": r["sac_code"] or "—",
            "quantity": _fmt_money(r["qty"]),
            "taxable_value": _fmt_money(r["taxable"]),
            "cgst_amount": _fmt_money(r["cgst"]),
            "sgst_amount": _fmt_money(r["sgst"]),
            "igst_amount": _fmt_money(r["igst"]),
            "total_gst": _fmt_money(r["cgst"] + r["sgst"] + r["igst"]),
            "total": _fmt_money(r["total"]),
        }
        for r in items_qs.order_by().values(
            "sac_code",
            service_name=Coalesce(
                NullIf("service__name", Value("")),
                NullIf("description", Value("")),
                Value("Uncategorized"),
            ),
            resolved_item_code=Coalesce(
                NullIf("item_code", Value("")),
                NullIf("service__code", Value("")),
                Value(""),
            ),
        ).annotate(
            qty=Sum("signed_quantity"),
            taxable=Sum("signed_taxable_value"),
            cgst=Sum("signed_cgst_amount"),
            sgst=Sum("signed_sgst_amount"),
            igst=Sum("signed_igst_amount"),
            total=Sum("signed_line_total"),
        ).order_by("-total", "service_name")
    ]
    unresolved_items_count = items_qs.filter(
        Q(service_category__isnull=True, service__isnull=True)
        | Q(taxable_value__gt=0, gst_rate=0, gst_rule_version__isnull=True, is_tax_overridden=False)
    ).exclude(id__in=adjusted_items).count()

    return {
        "period": {"start_date": str(start_date), "end_date": str(end_date)},
        "summary": {
            "total_inclusive_sales": _fmt_money(totals["grand"]),
            "taxable_sales": _fmt_money(totals["taxable"]),
            "cgst_total": _fmt_money(cgst_val),
            "sgst_total": _fmt_money(sgst_val),
            "igst_total": _fmt_money(igst_val),
            "total_gst": _fmt_money(cgst_val + sgst_val + igst_val),
            "grand_total": _fmt_money(totals["grand"]),
            "total_invoices": total_invoices,
            "total_input_gst_recorded": _fmt_money(total_input_gst),
            "eligible_itc_claimed": _fmt_money(eligible_itc),
            "unresolved_items_count": unresolved_items_count,
        },
        "service_wise_gst": service_wise_gst,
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
    ).exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED]).annotate(
        signed_grand=signed_invoice_amount("grand_total"),
        signed_due=signed_invoice_amount("balance_due"),
    )

    service_wise_revenue = [
        {
            "service": r["service__name"] or "Custom / Unlinked",
            "quantity": str(r["qty"]),
            "taxable_revenue": str(r["taxable"]),
            "total_revenue": str(r["total"]),
        }
        for r in InvoiceItem.objects.filter(invoice__in=valid_invoices).annotate(
            signed_qty=signed_invoice_amount("quantity", item=True),
            signed_taxable=signed_invoice_amount("taxable_value", item=True),
            signed_total=signed_invoice_amount("line_total", item=True),
        )
        .values("service__name")
        .annotate(qty=Sum("signed_qty"), taxable=Sum("signed_taxable"), total=Sum("signed_total"))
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
        .annotate(cnt=Count("id"), total=Sum("signed_grand"), due=Sum("signed_due"))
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


def export_gst_ca_xlsx(report_data: dict, start_date: date, end_date: date) -> bytes:
    """Multi-sheet CA-ready GST Excel workbook (Summary, Rate-Wise, Service-Wise, Category, HSN/SAC, Invoices)."""
    wb = Workbook()

    ws = wb.active
    ws.title = "GST Summary"
    ws.append(["Eknath Agro Tourism - GST Report", f"{start_date} to {end_date}"])
    ws.append(["Metric", "Value"])
    for k, v in report_data["summary"].items():
        ws.append([k.replace("_", " ").title(), v])

    def add_sheet(name: str, headers: list[str], rows: list[list]):
        s = wb.create_sheet(title=name[:31])
        s.append(headers)
        for row in rows:
            s.append(row)

    add_sheet(
        "Rate-Wise GST",
        ["GST Rate (%)", "Taxable Value", "CGST", "SGST", "IGST", "Total"],
        [[r["gst_rate"], r["taxable_value"], r["cgst_amount"], r["sgst_amount"], r["igst_amount"], r["total"]] for r in report_data.get("rate_wise_sales", [])],
    )
    add_sheet(
        "Service-Wise GST",
        ["Service", "Item Code", "SAC", "Qty", "Taxable", "CGST", "SGST", "IGST", "Total GST", "Inclusive Total"],
        [[r["service"], r["item_code"], r["sac_code"], r["quantity"], r["taxable_value"], r["cgst_amount"], r["sgst_amount"], r["igst_amount"], r["total_gst"], r["total"]] for r in report_data.get("service_wise_gst", [])],
    )
    add_sheet(
        "Category-Wise GST",
        ["Category", "Taxable", "CGST", "SGST", "IGST", "Total GST"],
        [[r["category"], r["taxable_value"], r["cgst_amount"], r["sgst_amount"], r["igst_amount"], r["total_gst"]] for r in report_data.get("category_wise_gst", [])],
    )
    add_sheet(
        "HSN SAC Summary",
        ["SAC Code", "Qty", "Taxable", "CGST", "SGST", "IGST", "Total"],
        [[r["sac_code"], r["quantity"], r["taxable_value"], r["cgst_amount"], r["sgst_amount"], r["igst_amount"], r["total"]] for r in report_data.get("hsn_sac_summary", [])],
    )
    add_sheet(
        "Invoice Register",
        ["Invoice #", "Type", "Date", "Customer", "GSTIN", "POS", "Taxable", "CGST", "SGST", "IGST", "Grand Total", "Status", "Review Required"],
        [[r["invoice_number"], r["invoice_type"], r["invoice_date"], r["customer_name"], r["customer_gstin"], r.get("place_of_supply_state_code", ""), r["taxable_amount"], r["cgst_amount"], r["sgst_amount"], r["igst_amount"], r["grand_total"], r["status"], "YES" if r.get("gst_review_required") else "NO"] for r in report_data.get("invoice_wise_breakdown", [])],
    )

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


def build_calendar_report(
    view_mode: str,
    anchor_date: date,
    *,
    service_category: int | None = None,
    item_code: str | None = None,
    payment_status: str | None = None,
    invoice_status: str | None = None,
) -> dict:
    """
    Build calendar-based business report for monthly, weekly, or daily window,
    including per-day metrics and the 12-metric summary for the selected date.
    """
    import calendar as py_calendar
    from datetime import timedelta

    if view_mode == "daily":
        start_date = anchor_date
        end_date = anchor_date
    elif view_mode == "weekly":
        start_date = anchor_date - timedelta(days=anchor_date.weekday())
        end_date = start_date + timedelta(days=6)
    else:
        view_mode = "monthly"
        last_day = py_calendar.monthrange(anchor_date.year, anchor_date.month)[1]
        start_date = anchor_date.replace(day=1)
        end_date = anchor_date.replace(day=last_day)

    inv_qs = Invoice.objects.filter(
        deleted_at__isnull=True,
        invoice_date__range=[start_date, end_date],
    )

    if invoice_status:
        inv_qs = inv_qs.filter(status=invoice_status)
    else:
        inv_qs = inv_qs.exclude(status=InvoiceStatus.DRAFT)

    if payment_status == "PAID":
        inv_qs = inv_qs.filter(status=InvoiceStatus.PAID)
    elif payment_status == "PARTIAL":
        inv_qs = inv_qs.filter(status=InvoiceStatus.PARTIALLY_PAID)
    elif payment_status == "UNPAID":
        inv_qs = inv_qs.filter(status=InvoiceStatus.ISSUED, paid_amount=0, advance_received=0)

    if service_category:
        inv_qs = inv_qs.filter(
            Q(items__service_category_id=service_category)
            | Q(items__service_category__isnull=True, items__service__category_id=service_category)
        ).distinct()
    if item_code:
        inv_qs = inv_qs.filter(
            Q(items__item_code__iexact=item_code) | Q(items__sac_code__iexact=item_code)
        ).distinct()

    bookings_qs = Booking.objects.filter(
        deleted_at__isnull=True,
        booking_date__range=[start_date, end_date],
    ).exclude(status="CANCELLED")

    payments_qs = Payment.objects.filter(
        payment_date__date__range=[start_date, end_date],
    )

    days_map: dict[date, dict] = {}
    cur = start_date
    while cur <= end_date:
        days_map[cur] = {
            "date": str(cur),
            "invoice_count": 0,
            "total_sales": Decimal("0.00"),
            "taxable_amount": Decimal("0.00"),
            "cgst_amount": Decimal("0.00"),
            "sgst_amount": Decimal("0.00"),
            "igst_amount": Decimal("0.00"),
            "total_gst": Decimal("0.00"),
            "total_discounts": Decimal("0.00"),
            "amount_received": Decimal("0.00"),
            "invoice_settled": Decimal("0.00"),
            "pending_amount": Decimal("0.00"),
            "cancelled_invoices": 0,
            "booking_count": 0,
            "payment_status": "NONE",
        }
        cur += timedelta(days=1)

    for inv in inv_qs.prefetch_related("items"):
        bucket = days_map.get(inv.invoice_date)
        if not bucket:
            continue
        if inv.status == InvoiceStatus.CANCELLED:
            bucket["cancelled_invoices"] += 1
            continue
        sign = Decimal("-1") if inv.invoice_type == InvoiceType.CREDIT_NOTE else Decimal("1")
        bucket["invoice_count"] += 1
        bucket["total_sales"] += sign * inv.grand_total
        bucket["taxable_amount"] += sign * inv.taxable_amount
        bucket["cgst_amount"] += sign * inv.cgst_amount
        bucket["sgst_amount"] += sign * inv.sgst_amount
        bucket["igst_amount"] += sign * inv.igst_amount
        bucket["total_gst"] += sign * (inv.cgst_amount + inv.sgst_amount + inv.igst_amount)
        bucket["total_discounts"] += sign * inv.discount_amount
        bucket["invoice_settled"] += sign * (inv.advance_received + inv.paid_amount)
        bucket["pending_amount"] += sign * inv.balance_due

    for pay in payments_qs:
        local_date = timezone.localtime(pay.payment_date).date()
        bucket = days_map.get(local_date)
        if bucket:
            if pay.payment_type == "REFUND":
                bucket["amount_received"] -= pay.amount
            else:
                bucket["amount_received"] += pay.amount

    for bk in bookings_qs:
        bucket = days_map.get(bk.booking_date)
        if bucket:
            bucket["booking_count"] += 1

    days_list = []
    for cur_date in sorted(days_map.keys()):
        b = days_map[cur_date]
        if b["invoice_count"] > 0:
            if b["pending_amount"] <= Decimal("0.00"):
                b["payment_status"] = "PAID"
            elif b["invoice_settled"] > Decimal("0.00"):
                b["payment_status"] = "PARTIAL"
            else:
                b["payment_status"] = "UNPAID"
        days_list.append(
            {
                "date": b["date"],
                "invoice_count": b["invoice_count"],
                "total_sales": str(b["total_sales"]),
                "taxable_amount": str(b["taxable_amount"]),
                "cgst_amount": str(b["cgst_amount"]),
                "sgst_amount": str(b["sgst_amount"]),
                "igst_amount": str(b["igst_amount"]),
                "total_gst": str(b["total_gst"]),
                "total_discounts": str(b["total_discounts"]),
                "amount_received": str(b["amount_received"]),
                "pending_amount": str(b["pending_amount"]),
                "cancelled_invoices": b["cancelled_invoices"],
                "booking_count": b["booking_count"],
                "payment_status": b["payment_status"],
            }
        )

    selected_summary = next((d for d in days_list if d["date"] == str(anchor_date)), None)
    if selected_summary is None:
        selected_summary = {
            "date": str(anchor_date),
            "invoice_count": 0,
            "total_sales": "0.00",
            "taxable_amount": "0.00",
            "cgst_amount": "0.00",
            "sgst_amount": "0.00",
            "igst_amount": "0.00",
            "total_gst": "0.00",
            "total_discounts": "0.00",
            "amount_received": "0.00",
            "pending_amount": "0.00",
            "cancelled_invoices": 0,
            "booking_count": 0,
            "payment_status": "NONE",
        }

    return {
        "view": view_mode,
        "anchor_date": str(anchor_date),
        "start_date": str(start_date),
        "end_date": str(end_date),
        "days": days_list,
        "selected_day_summary": selected_summary,
    }
