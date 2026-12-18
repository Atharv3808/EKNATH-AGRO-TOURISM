import csv
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO

from django.db.models import Case, Count, DecimalField, F, Q, Sum, When
from django.db.models.functions import TruncDate, TruncMonth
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
            "quantity": str(r["qty"]),
            "taxable_value": str(r["taxable"]),
            "cgst_amount": str(r["cgst"]),
            "sgst_amount": str(r["sgst"]),
            "igst_amount": str(r["igst"]),
            "total": str(r["total"]),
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
            "gst_rate": str(r["gst_rate"]),
            "taxable_value": str(r["taxable"]),
            "cgst_amount": str(r["cgst"]),
            "sgst_amount": str(r["sgst"]),
            "igst_amount": str(r["igst"]),
            "total": str(r["total"]),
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
            taxable=Sum("signed_taxable_value"),
            cgst=Sum("signed_cgst_amount"),
            sgst=Sum("signed_sgst_amount"),
            igst=Sum("signed_igst_amount"),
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
             "status": r["invoice__status"]}
            for r in items_qs.values("invoice_id", "invoice__invoice_number", "invoice__invoice_type",
                "invoice__invoice_date", "invoice__customer__name", "invoice__customer__gstin", "invoice__status")
            .annotate(taxable=Sum("signed_taxable_value"), cgst=Sum("signed_cgst_amount"),
                sgst=Sum("signed_sgst_amount"), igst=Sum("signed_igst_amount"), grand=Sum("signed_line_total"))
            .order_by("-invoice__invoice_date", "-invoice_id")[:100]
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
    ).exclude(invoice_type=InvoiceType.CREDIT_NOTE)

    if invoice_status:
        inv_qs = inv_qs.filter(status=invoice_status)
    if payment_status:
        inv_qs = inv_qs.filter(payment_status=payment_status)
    if service_category:
        inv_qs = inv_qs.filter(items__service_category_id=service_category).distinct()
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
        bucket["invoice_count"] += 1
        bucket["total_sales"] += inv.grand_total
        bucket["taxable_amount"] += inv.taxable_amount
        bucket["cgst_amount"] += inv.cgst_amount
        bucket["sgst_amount"] += inv.sgst_amount
        bucket["igst_amount"] += inv.igst_amount
        bucket["total_gst"] += inv.cgst_amount + inv.sgst_amount + inv.igst_amount
        bucket["total_discounts"] += inv.discount_amount
        bucket["pending_amount"] += inv.balance_due

    for pay in payments_qs:
        bucket = days_map.get(pay.payment_date.date())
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
            elif b["amount_received"] > Decimal("0.00"):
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
