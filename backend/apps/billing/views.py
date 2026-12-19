from decimal import Decimal
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import RoleCode
from apps.accounts.permissions import IsManagerOrAbove, IsStaffOrAbove, ReadAllStaffWriteAdminOrAbove
from apps.bookings.models import Booking
from apps.core.audit import log_audit_event
from apps.core.models import BusinessProfile, FinancialYear
from apps.gst.engine import calculate_line_gst, find_applicable_approved_rule

from .booking_conversion import booking_item_service, calculate_booking_lines, serialize_booking_lines
from .models import Invoice, InvoiceItem, InvoiceStatus, InvoiceTemplateConfig, InvoiceType
from .pdf import generate_invoice_pdf_bytes
from .tax_adjustments import TaxAdjustmentInput, adjustment_options, apply_tax_adjustment
from .serializers import (
    FromBookingSerializer,
    InvoiceCancelSerializer,
    InvoiceSerializer,
    InvoiceTemplateConfigSerializer,
)
from .services import (
    cancel_invoice,
    duplicate_invoice_as_draft,
    generate_draft_reference,
    issue_invoice,
    recalculate_invoice_totals,
)


class InvoiceViewSet(viewsets.ModelViewSet):
    """
    GST Billing & Invoice Management API:
    Drafts, atomic FY-numbered issuance, cancellation, Credit/Debit Notes, duplication, and A4 PDF.
    """

    serializer_class = InvoiceSerializer
    permission_classes = [IsStaffOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status", "invoice_type", "customer", "booking", "financial_year", "supply_type"]
    search_fields = ["invoice_number", "draft_reference", "customer__name", "customer__mobile"]
    ordering_fields = ["id", "invoice_date", "grand_total", "created_at"]

    def get_queryset(self):
        qs = (
            Invoice.objects.filter(deleted_at__isnull=True)
            .select_related("customer", "booking", "financial_year", "tax_snapshot")
            .prefetch_related("items")
        )
        if self.request.query_params.get("outstanding") == "true":
            qs = qs.filter(balance_due__gt=0).exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
        return qs

    def perform_destroy(self, instance):
        if instance.status != InvoiceStatus.DRAFT:
            raise ValidationError("Only DRAFT invoices can be deleted. Issued invoices must be cancelled.")
        instance.deleted_at = timezone.now()
        instance.save(update_fields=["deleted_at", "updated_at"])
        log_audit_event(
            user=self.request.user,
            action="DELETE",
            model_name="Invoice",
            object_id=instance.id,
            object_repr=str(instance),
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="issue")
    def issue(self, request, pk=None):
        invoice = self.get_object()
        issued = issue_invoice(invoice, request.user)
        return Response(self.get_serializer(issued).data)

    @extend_schema(request=InvoiceCancelSerializer)
    @action(detail=True, methods=["post"], url_path="cancel", permission_classes=[IsManagerOrAbove])
    def cancel(self, request, pk=None):
        invoice = self.get_object()
        serializer = InvoiceCancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cancelled = cancel_invoice(invoice, request.user, serializer.validated_data["cancellation_reason"])
        return Response(self.get_serializer(cancelled).data)

    @action(detail=True, methods=["get", "post"], url_path="apply-gst", permission_classes=[IsManagerOrAbove])
    def apply_gst(self, request, pk=None):
        invoice = self.get_object()
        if request.method == "GET":
            pos = request.query_params.get("place_of_supply_state_code") or invoice.place_of_supply_state_code
            return Response({"place_of_supply_state_code": pos, "lines": adjustment_options(invoice, pos)})
        serializer = TaxAdjustmentInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        note = apply_tax_adjustment(invoice.id, request.user, data["place_of_supply_state_code"], data["lines"])
        return Response(self.get_serializer(note).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="duplicate")
    def duplicate(self, request, pk=None):
        invoice = self.get_object()
        if invoice.items.filter(tax_adjustment_for__isnull=False).exists():
            raise ValidationError("Tax adjustment notes cannot be duplicated.")
        dup = duplicate_invoice_as_draft(invoice, request.user)
        return Response(self.get_serializer(dup).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=InvoiceSerializer)
    @action(detail=True, methods=["post"], url_path="credit-note", permission_classes=[IsManagerOrAbove])
    def create_credit_note(self, request, pk=None):
        parent = self.get_object()
        if parent.status == InvoiceStatus.DRAFT:
            raise ValidationError("Cannot create a Credit Note against a DRAFT invoice.")
        return self._create_note(request, parent, InvoiceType.CREDIT_NOTE)

    @extend_schema(request=InvoiceSerializer)
    @action(detail=True, methods=["post"], url_path="debit-note", permission_classes=[IsManagerOrAbove])
    def create_debit_note(self, request, pk=None):
        parent = self.get_object()
        if parent.status == InvoiceStatus.DRAFT:
            raise ValidationError("Cannot create a Debit Note against a DRAFT invoice.")
        return self._create_note(request, parent, InvoiceType.DEBIT_NOTE)

    def _create_note(self, request, parent: Invoice, note_type: str):
        data = request.data.copy()
        data["customer"] = parent.customer_id
        data["booking"] = parent.booking_id
        data["parent_invoice"] = parent.id
        data["invoice_type"] = note_type
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        note = serializer.save()
        return Response(self.get_serializer(note).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: OpenApiTypes.BINARY})
    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request, pk=None):
        invoice = self.get_object()
        lang = (request.query_params.get("lang") or "en").lower()
        if lang not in ("en", "mr"):
            lang = "en"
        pdf_bytes = generate_invoice_pdf_bytes(invoice, lang=lang)
        filename = (invoice.invoice_number or invoice.draft_reference).replace("/", "_")
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{filename}.pdf"'
        return response

    @action(detail=False, methods=["get"], url_path="booking-preview")
    def booking_preview(self, request):
        try:
            booking_id = int(request.query_params.get("booking_id", ""))
            selected = [int(x) for x in request.query_params.getlist("item_id")]
        except (TypeError, ValueError):
            raise ValidationError({"booking_id": "Provide valid booking and item IDs."})
        booking = get_object_or_404(
            Booking.objects.select_related("customer"), pk=booking_id, deleted_at__isnull=True
        )
        from apps.bookings.models import BookingStatus
        from django.db.models import Sum
        active = Invoice.objects.filter(
            booking=booking, deleted_at__isnull=True, invoice_type=InvoiceType.TAX_INVOICE
        ).exclude(status=InvoiceStatus.CANCELLED)
        billed = set(InvoiceItem.objects.filter(invoice__in=active).values_list("booking_item_id", flat=True))
        items = booking.items.select_related("service__category", "resource__service__category").all()
        if selected:
            if len(set(selected)) != len(selected) or items.filter(id__in=selected).count() != len(selected):
                raise ValidationError({"item_id": "Select unique items belonging to this booking."})
            items = items.filter(id__in=selected)
        else:
            items = items.exclude(id__in=billed)
        if any(item.id in billed for item in items):
            raise ValidationError({"item_id": "Selected items have already been billed."})
        profile = BusinessProfile.objects.filter(is_active=True).first()
        lines = calculate_booking_lines(booking, items, profile.state_code if profile else "27", timezone.localdate(), preview=True)
        rows, totals = serialize_booking_lines(lines)
        applied = active.aggregate(total=Sum("advance_received"))["total"] or Decimal("0.00")
        advance = min(max(Decimal("0.00"), booking.advance_received - applied), Decimal(totals["grand_total"]))
        return Response({
            "booking_id": booking.id, "booking_reference": booking.booking_reference,
            "customer": booking.customer_id, "customer_name": booking.customer.name,
            "customer_mobile": booking.customer.mobile, "customer_address": booking.customer.address,
            "customer_gstin": booking.customer.gstin, "status": booking.status,
            "items": rows, "totals": totals, "advance_received": str(advance),
            "balance_due": str(Decimal(totals["grand_total"]) - advance),
            "existing_invoices": list(active.values("id", "invoice_number", "draft_reference", "status")),
            "can_generate": booking.status not in (BookingStatus.CANCELLED, BookingStatus.NO_SHOW) and bool(rows),
        })

    @extend_schema(request=FromBookingSerializer, responses=InvoiceSerializer)
    @action(detail=False, methods=["post"], url_path="from-booking")
    def from_booking(self, request, pk=None):
        """
        Convert a booking (or selected booking items) into a DRAFT invoice.
        Supports creating multiple invoices against a single booking.
        """
        serializer = FromBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data

        from apps.bookings.models import BookingStatus
        from django.db.models import Sum

        with transaction.atomic():
            booking = get_object_or_404(
                Booking.objects.select_for_update(), pk=d["booking_id"], deleted_at__isnull=True
            )
            if booking.status in (BookingStatus.CANCELLED, BookingStatus.NO_SHOW):
                raise ValidationError(
                    f"Cannot generate an invoice for a {booking.status} booking."
                )

            active_invoices = Invoice.objects.filter(
                booking=booking,
                deleted_at__isnull=True,
                invoice_type=InvoiceType.TAX_INVOICE,
            ).exclude(status=InvoiceStatus.CANCELLED)

            allow_additional = bool(request.data.get("allow_additional"))
            if active_invoices.exists() and not d.get("booking_item_ids") and not allow_additional:
                existing = active_invoices.first()
                raise ValidationError(
                    f"An active invoice ({existing.invoice_number or existing.draft_reference}) "
                    f"already exists for booking {booking.booking_reference}."
                )

            fy = FinancialYear.objects.filter(is_active=True).first()
            if not fy:
                raise ValidationError("No active financial year configured.")

            profile = BusinessProfile.objects.filter(is_active=True).first()
            biz_state_code = profile.state_code if profile else "27"

            items_qs = booking.items.select_related("service__category", "resource__service__category").all()
            selected_ids = d.get("booking_item_ids") or []
            if selected_ids:
                if len(set(selected_ids)) != len(selected_ids) or items_qs.filter(id__in=selected_ids).count() != len(selected_ids):
                    raise ValidationError({"booking_item_ids": "Select unique items belonging to this booking."})
                items_qs = items_qs.filter(id__in=selected_ids)
            if not items_qs.exists():
                raise ValidationError("No booking items found to convert.")
            billed_ids = InvoiceItem.objects.filter(invoice__in=active_invoices).values_list("booking_item_id", flat=True)
            if items_qs.filter(id__in=billed_ids).exists():
                raise ValidationError({"booking_item_ids": "One or more items have already been billed."})

            already_applied_adv = (
                active_invoices.aggregate(total=Sum("advance_received"))["total"] or Decimal("0.00")
            )
            remaining_adv = max(Decimal("0.00"), booking.advance_received - already_applied_adv)
            adv_to_apply = d["advance_received"] if "advance_received" in request.data else remaining_adv
            if adv_to_apply < 0 or adv_to_apply > remaining_adv:
                raise ValidationError({"advance_received": "Advance exceeds the unallocated booking advance."})

            inv = Invoice.objects.create(
                draft_reference=generate_draft_reference(),
                invoice_type=InvoiceType.TAX_INVOICE,
                financial_year=fy,
                customer=booking.customer,
                booking=booking,
                status=InvoiceStatus.DRAFT,
                invoice_date=timezone.localdate(),
                place_of_supply_state=profile.state if profile else "Maharashtra",
                place_of_supply_state_code=biz_state_code,
                advance_received=adv_to_apply,
                notes=d.get("notes", "") or booking.special_requirements,
                created_by=request.user,
            )

            lines = calculate_booking_lines(booking, items_qs, biz_state_code, inv.invoice_date,
                actor=request.user, confirmations=d.get("supply_confirmations"))
            if lines:
                inv.place_of_supply_state_code = lines[0][2].place_of_supply_state_code
                inv.place_of_supply_state = (
                    profile.state if profile and inv.place_of_supply_state_code == biz_state_code
                    else booking.customer.state
                )
                inv.supply_type = lines[0][2].supply_type
                inv.save(update_fields=["place_of_supply_state_code", "place_of_supply_state", "supply_type"])
            for b_item, rule, calc in lines:
                service = booking_item_service(b_item)
                InvoiceItem.objects.create(
                    invoice=inv, service=service,
                    service_category=service.category if service else None,
                    booking_item=b_item, gst_rule_version=rule,
                    description=b_item.description,
                    item_code=service.code if service else "",
                    sac_code=calc.sac_code, quantity=b_item.quantity,
                    unit_price=b_item.unit_price, discount_amount=b_item.discount_amount,
                    is_tax_inclusive=True,
                    taxable_value=calc.taxable_value, gst_rate=calc.gst_rate,
                    cgst_rate=calc.cgst_rate, cgst_amount=calc.cgst_amount,
                    sgst_rate=calc.sgst_rate, sgst_amount=calc.sgst_amount,
                    igst_rate=calc.igst_rate, igst_amount=calc.igst_amount,
                    line_total=calc.line_total, itc_eligible=calc.itc_eligible,
                    supply_confirmation_reason=d.get("supply_confirmations", {}).get(str(b_item.id), ""),
                )

            recalculate_invoice_totals(inv)
            if inv.advance_received > inv.grand_total:
                if "advance_received" in request.data:
                    raise ValidationError({"advance_received": "Advance exceeds the invoice total."})
                inv.advance_received = inv.grand_total
                inv.save(update_fields=["advance_received"])
                recalculate_invoice_totals(inv)
            log_audit_event(
                user=request.user,
                action="CREATE",
                model_name="Invoice",
                object_id=inv.id,
                object_repr=f"Generated from booking {booking.booking_reference}",
                request=request,
            )

        return Response(self.get_serializer(inv).data, status=status.HTTP_201_CREATED)


class InvoiceTemplateConfigView(APIView):
    """Read (all staff) / Update (Admin+) persistent invoice template customization."""

    permission_classes = [ReadAllStaffWriteAdminOrAbove]

    def get(self, request):
        cfg = InvoiceTemplateConfig.get_active()
        return Response(InvoiceTemplateConfigSerializer(cfg, context={"request": request}).data)

    def put(self, request):
        cfg = InvoiceTemplateConfig.get_active()
        serializer = InvoiceTemplateConfigSerializer(
            cfg, data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request):
        cfg = InvoiceTemplateConfig.get_active()
        serializer = InvoiceTemplateConfigSerializer(
            cfg, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class InvoiceTemplateAssetView(APIView):
    """Upload or remove logo / authorized signature images with strict validation."""

    permission_classes = [ReadAllStaffWriteAdminOrAbove]
    parser_classes = [MultiPartParser, FormParser]

    ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
    MAX_BYTES = 2 * 1024 * 1024  # 2 MB

    def post(self, request):
        asset_type = request.data.get("asset_type", "logo")
        if asset_type not in ("logo", "signature_image"):
            raise ValidationError({"asset_type": "Must be 'logo' or 'signature_image'."})
        file_obj = request.FILES.get("file")
        if not file_obj:
            raise ValidationError({"file": "Image file is required."})
        if file_obj.size > self.MAX_BYTES:
            raise ValidationError({"file": "Image size must not exceed 2 MB."})
        if file_obj.content_type not in self.ALLOWED_TYPES:
            raise ValidationError({"file": "Only JPEG, PNG, and WEBP images are allowed."})

        from PIL import Image

        try:
            img = Image.open(file_obj)
            img.verify()
            file_obj.seek(0)
        except Exception:
            raise ValidationError({"file": "Invalid or corrupted image file."})

        cfg = InvoiceTemplateConfig.get_active()
        setattr(cfg, asset_type, file_obj)
        cfg.save(update_fields=[asset_type, "updated_at"])
        return Response(InvoiceTemplateConfigSerializer(cfg, context={"request": request}).data)

    def delete(self, request):
        asset_type = request.query_params.get("asset_type", "logo")
        if asset_type not in ("logo", "signature_image"):
            raise ValidationError({"asset_type": "Must be 'logo' or 'signature_image'."})
        cfg = InvoiceTemplateConfig.get_active()
        field = getattr(cfg, asset_type)
        if field:
            field.delete(save=False)
        setattr(cfg, asset_type, None)
        cfg.save(update_fields=[asset_type, "updated_at"])
        return Response(InvoiceTemplateConfigSerializer(cfg, context={"request": request}).data)


class InvoiceTemplateResetView(APIView):
    """Reset invoice template customization back to factory defaults."""

    permission_classes = [ReadAllStaffWriteAdminOrAbove]

    def post(self, request):
        cfg = InvoiceTemplateConfig.get_active()
        if cfg.logo:
            cfg.logo.delete(save=False)
        if cfg.signature_image:
            cfg.signature_image.delete(save=False)
        cfg.delete()
        fresh = InvoiceTemplateConfig.get_active()
        return Response(InvoiceTemplateConfigSerializer(fresh, context={"request": request}).data)
