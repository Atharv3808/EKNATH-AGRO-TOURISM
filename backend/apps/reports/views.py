from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAccountantOrAbove, IsStaffOrAbove
from apps.billing.models import Invoice, InvoiceStatus
from apps.bookings.models import Booking, BookingStatus
from apps.core.models import FinancialYear
from apps.expenses.models import Expense
from apps.payments.models import Payment, PaymentType

from .services import (
    build_calendar_report,
    build_financial_report,
    build_gst_report,
    build_operational_report,
    export_report_csv,
    export_report_pdf,
    export_report_xlsx,
    export_gst_ca_xlsx,
    signed_invoice_amount,
)


def resolve_date_range(request):
    today = timezone.localdate()
    preset = request.query_params.get("range", "month")

    if preset == "today":
        return today, today
    if preset == "yesterday":
        y = today - timedelta(days=1)
        return y, y
    if preset == "week":
        start = today - timedelta(days=today.weekday())
        return start, today
    if preset == "year":
        return today.replace(month=1, day=1), today
    if preset == "fy":
        fy = FinancialYear.objects.filter(is_active=True).first()
        if fy:
            return fy.start_date, fy.end_date
        fy_start_year = today.year if today.month >= 4 else today.year - 1
        return today.replace(year=fy_start_year, month=4, day=1), today
    if preset == "custom":
        d_from = parse_date(request.query_params.get("date_from", "")) or today.replace(day=1)
        d_to = parse_date(request.query_params.get("date_to", "")) or today
        if d_from > d_to:
            raise ValidationError("date_from must be on or before date_to.")
        return d_from, d_to

    return today.replace(day=1), today


class DashboardSummaryView(APIView):
    """Live database-backed business dashboard KPIs, charts, and recent activity."""

    permission_classes = [IsStaffOrAbove]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        today = timezone.localdate()
        start_date, end_date = resolve_date_range(request)

        valid_invoices = Invoice.objects.filter(deleted_at__isnull=True).exclude(
            status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED]
        ).annotate(
            signed_grand=signed_invoice_amount("grand_total"),
            signed_taxable=signed_invoice_amount("taxable_amount"),
            signed_due=signed_invoice_amount("balance_due"),
        )
        period_invoices = valid_invoices.filter(invoice_date__range=[start_date, end_date])
        today_invoices = valid_invoices.filter(invoice_date=today)

        today_revenue = today_invoices.aggregate(total=Sum("signed_grand"))["total"] or Decimal("0.00")
        period_revenue = period_invoices.aggregate(total=Sum("signed_grand"))["total"] or Decimal("0.00")
        period_taxable_revenue = period_invoices.aggregate(total=Sum("signed_taxable"))["total"] or Decimal("0.00")
        pending_payments = valid_invoices.aggregate(total=Sum("signed_due"))["total"] or Decimal("0.00")

        valid_payments = Payment.objects.exclude(payment_type=PaymentType.REFUND)
        today_collections = (
            valid_payments.filter(payment_date__date=today).aggregate(total=Sum("amount"))["total"]
            or Decimal("0.00")
        )
        today_cash = (
            valid_payments.filter(payment_date__date=today, payment_method="CASH").aggregate(total=Sum("amount"))["total"]
            or Decimal("0.00")
        )
        today_upi_bank = (
            valid_payments.filter(
                payment_date__date=today, payment_method__in=["UPI", "BANK_TRANSFER", "CARD"]
            ).aggregate(total=Sum("amount"))["total"]
            or Decimal("0.00")
        )
        today_expenses = (
            Expense.objects.filter(deleted_at__isnull=True, expense_date=today)
            .aggregate(total=Sum(F("amount") + F("gst_amount")))["total"]
            or Decimal("0.00")
        )
        total_advance = (
            valid_payments.filter(payment_type=PaymentType.ADVANCE).aggregate(total=Sum("amount"))["total"]
            or Decimal("0.00")
        )

        period_expenses = (
            Expense.objects.filter(deleted_at__isnull=True, expense_date__range=[start_date, end_date])
            .aggregate(total=Sum(F("amount") + F("gst_amount")))["total"]
            or Decimal("0.00")
        )

        bookings_qs = Booking.objects.filter(deleted_at__isnull=True)
        total_bookings = bookings_qs.filter(booking_date__range=[start_date, end_date]).count()
        upcoming_bookings = bookings_qs.filter(
            start_datetime__date__gte=today,
            status__in=[BookingStatus.CONFIRMED, BookingStatus.TENTATIVE],
        ).count()
        bookings_awaiting_billing = (
            bookings_qs.exclude(status__in=[BookingStatus.CANCELLED, BookingStatus.NO_SHOW])
            .exclude(
                invoices__deleted_at__isnull=True,
                invoices__status__in=[
                    InvoiceStatus.DRAFT,
                    InvoiceStatus.ISSUED,
                    InvoiceStatus.PARTIALLY_PAID,
                    InvoiceStatus.PAID,
                ],
            )
            .count()
        )
        paid_invoices_count = valid_invoices.filter(status=InvoiceStatus.PAID).count()
        pending_invoices_count = valid_invoices.filter(
            status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]
        ).count()

        revenue_trend = [
            {"date": str(r["invoice_date"]), "revenue": str(r["total"])}
            for r in period_invoices.values("invoice_date")
            .annotate(total=Sum("signed_grand"))
            .order_by("invoice_date")
        ]
        expense_breakdown = [
            {"category": r["category"], "total": str(r["total"])}
            for r in Expense.objects.filter(
                deleted_at__isnull=True, expense_date__range=[start_date, end_date]
            )
            .values("category")
            .annotate(total=Sum(F("amount") + F("gst_amount")))
            .order_by("-total")
        ]
        payment_methods = [
            {"method": r["payment_method"], "total": str(r["total"])}
            for r in valid_payments.filter(payment_date__date__range=[start_date, end_date])
            .values("payment_method")
            .annotate(total=Sum("amount"))
            .order_by("-total")
        ]
        booking_stats = [
            {"status": r["status"], "count": r["count"]}
            for r in bookings_qs.values("status").annotate(count=Count("id"))
        ]

        recent_invoices = [
            {
                "id": inv.id,
                "invoice_number": inv.invoice_number or inv.draft_reference,
                "customer_name": inv.customer.name,
                "grand_total": str(inv.grand_total),
                "status": inv.status,
                "invoice_date": str(inv.invoice_date),
            }
            for inv in valid_invoices.select_related("customer").order_by("-invoice_date", "-id")[:5]
        ]
        recent_payments = [
            {
                "id": p.id,
                "payment_reference": p.payment_reference,
                "customer_name": p.customer.name,
                "amount": str(p.amount),
                "payment_method": p.payment_method,
                "payment_date": p.payment_date.isoformat(),
            }
            for p in Payment.objects.select_related("customer").order_by("-payment_date", "-id")[:5]
        ]

        return Response(
            {
                "range": {"start_date": str(start_date), "end_date": str(end_date)},
                "kpis": {
                    "today_revenue": str(today_revenue),
                    "today_collections": str(today_collections),
                    "total_invoices": period_invoices.count(),
                    "pending_customer_payments": str(pending_payments),
                    "total_advance_received": str(total_advance),
                    "period_invoiced_revenue": str(period_revenue),
                    "period_expenses": str(period_expenses),
                    "estimated_operating_surplus": str(Decimal(period_taxable_revenue) - Decimal(period_expenses)),
                    "total_bookings": total_bookings,
                    "upcoming_bookings": upcoming_bookings,
                    "bookings_awaiting_billing": bookings_awaiting_billing,
                    "paid_invoices": paid_invoices_count,
                    "pending_invoices": pending_invoices_count,
                },
                "today_summary": {
                    "date": str(today),
                    "invoices_count": today_invoices.count(),
                    "invoiced_total": str(today_revenue),
                    "cash_collected": str(today_cash),
                    "upi_bank_collected": str(today_upi_bank),
                    "expenses_total": str(today_expenses),
                    "estimated_profit": str(Decimal(today_revenue) - Decimal(today_expenses)),
                },
                "charts": {
                    "revenue_trend": revenue_trend,
                    "expense_breakdown": expense_breakdown,
                    "payment_methods": payment_methods,
                    "booking_stats": booking_stats,
                },
                "recent_invoices": recent_invoices,
                "recent_payments": recent_payments,
            }
        )


class CalendarReportView(APIView):
    permission_classes = [IsAccountantOrAbove]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        view_mode = request.query_params.get("view", "monthly")
        anchor = parse_date(request.query_params.get("date", "")) or timezone.localdate()
        svc_cat = request.query_params.get("service_category")
        return Response(
            build_calendar_report(
                view_mode,
                anchor,
                service_category=int(svc_cat) if svc_cat and svc_cat.isdigit() else None,
                item_code=(request.query_params.get("item_code") or "").strip() or None,
                payment_status=(request.query_params.get("payment_status") or "").strip() or None,
                invoice_status=(request.query_params.get("invoice_status") or "").strip() or None,
            )
        )


class FinancialReportView(APIView):
    permission_classes = [IsAccountantOrAbove]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        start_date, end_date = resolve_date_range(request)
        return Response(build_financial_report(start_date, end_date))


def gst_report_filters(request):
    category = request.query_params.get("category")
    rate = request.query_params.get("gst_rate")
    try:
        category_id = int(category) if category else None
        gst_rate = Decimal(rate) if rate else None
        if category_id is not None and category_id <= 0:
            raise ValueError
        if gst_rate is not None and (not gst_rate.is_finite() or not 0 <= gst_rate <= 100):
            raise ValueError
    except (ValueError, InvalidOperation):
        raise ValidationError("Invalid service category or GST rate.")
    return {"category_id": category_id, "gst_rate": gst_rate}


class GSTReportView(APIView):
    permission_classes = [IsAccountantOrAbove]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        start_date, end_date = resolve_date_range(request)
        return Response(build_gst_report(start_date, end_date, **gst_report_filters(request)))


class OperationalReportView(APIView):
    permission_classes = [IsAccountantOrAbove]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        start_date, end_date = resolve_date_range(request)
        return Response(build_operational_report(start_date, end_date))


class ReportExportView(APIView):
    permission_classes = [IsAccountantOrAbove]

    @extend_schema(responses={200: OpenApiTypes.BINARY})
    def get(self, request):
        report_type = request.query_params.get("type", "financial")
        export_format = request.query_params.get("export_format", "csv")
        start_date, end_date = resolve_date_range(request)

        if report_type == "financial":
            data = build_financial_report(start_date, end_date)
            title = f"Financial Report ({start_date} to {end_date})"
            headers = ["Metric", "Amount (INR)"]
            rows = [[k.replace("_", " ").title(), v] for k, v in data["summary"].items()]
        elif report_type == "gst":
            data = build_gst_report(start_date, end_date, **gst_report_filters(request))
            title = f"GST SAC Summary ({start_date} to {end_date})"
            headers = ["SAC Code", "Qty", "Taxable", "CGST", "SGST", "IGST", "Total"]
            rows = [
                [
                    r["sac_code"],
                    r["quantity"],
                    r["taxable_value"],
                    r["cgst_amount"],
                    r["sgst_amount"],
                    r["igst_amount"],
                    r["total"],
                ]
                for r in data["hsn_sac_summary"]
            ]
        elif report_type == "operational":
            data = build_operational_report(start_date, end_date)
            title = f"Service-wise Revenue ({start_date} to {end_date})"
            headers = ["Service", "Quantity", "Taxable Revenue", "Total Revenue"]
            rows = [
                [r["service"], r["quantity"], r["taxable_revenue"], r["total_revenue"]]
                for r in data["service_wise_revenue"]
            ]
        else:
            raise ValidationError("type must be financial, gst, or operational.")

        filename = f"eknath_{report_type}_{start_date}_{end_date}"
        if export_format == "csv":
            content = export_report_csv(headers, rows)
            resp = HttpResponse(content, content_type="text/csv")
            resp["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
            return resp
        if export_format == "xlsx":
            if report_type == "gst":
                content = export_gst_ca_xlsx(data, start_date, end_date)
            else:
                content = export_report_xlsx(title, headers, rows)
            resp = HttpResponse(
                content,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            resp["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
            return resp
        if export_format == "pdf":
            content = export_report_pdf(title, headers, rows)
            resp = HttpResponse(content, content_type="application/pdf")
            resp["Content-Disposition"] = f'inline; filename="{filename}.pdf"'
            return resp

        raise ValidationError("export_format must be csv, xlsx, or pdf.")
