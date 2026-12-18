from datetime import datetime, time, timedelta
from decimal import Decimal
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import RoleCode
from apps.accounts.permissions import IsManagerOrAbove, IsStaffOrAbove, ReadAllStaffWriteManagerOrAbove
from apps.catalog.models import OccupancyStatus, Resource
from apps.core.audit import log_audit_event

from .models import (
    ACTIVE_RESERVATION_STATUSES,
    Booking,
    BookingItem,
    BookingLedgerEntry,
    BookingStatus,
    LedgerEntryType,
    ResourceBlock,
)
from .serializers import (
    BookingCancelSerializer,
    BookingCheckInSerializer,
    BookingCheckOutSerializer,
    BookingHistorySerializer,
    BookingLedgerEntrySerializer,
    BookingSerializer,
    ResourceBlockSerializer,
)
from .services import (
    recalculate_booking_totals,
    record_booking_history,
    update_booking_resources_occupancy,
    validate_resources_availability,
)


class BookingViewSet(viewsets.ModelViewSet):
    """
    Complete Booking & Operations API:
    CRUD, availability validation, check-in/check-out, ledger, calendar, and dashboard.
    """

    serializer_class = BookingSerializer
    permission_classes = [IsStaffOrAbove]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status", "booking_kind", "booking_scope", "customer"]
    search_fields = ["booking_reference", "customer__name", "customer__mobile"]
    ordering_fields = ["id", "booking_date", "start_datetime", "created_at", "agreed_value"]

    def get_queryset(self):
        qs = (
            Booking.objects.filter(deleted_at__isnull=True)
            .select_related("customer")
            .prefetch_related("items__service__category", "items__resource", "invoices", "payments")
        )
        date_from = self.request.query_params.get("date_from")
        date_to = self.request.query_params.get("date_to")
        resource_id = self.request.query_params.get("resource")

        if date_from:
            d = parse_date(date_from)
            if d:
                qs = qs.filter(end_datetime__date__gte=d)
        if date_to:
            d = parse_date(date_to)
            if d:
                qs = qs.filter(start_datetime__date__lte=d)
        if resource_id:
            qs = qs.filter(items__resource_id=resource_id).distinct()
        return qs

    @action(detail=False, methods=["get"], url_path="pending-bills")
    def pending_bills(self, request):
        """List bookings eligible for billing with billing_status & payment_status filters."""
        qs = self.get_queryset().exclude(status__in=[BookingStatus.CANCELLED, BookingStatus.NO_SHOW])

        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(booking_reference__icontains=search)
                | Q(customer__name__icontains=search)
                | Q(customer__mobile__icontains=search)
            )

        category_id = request.query_params.get("category")
        if category_id:
            qs = qs.filter(items__service__category_id=category_id).distinct()

        billing_filter = request.query_params.get("billing_status", "").strip()
        payment_filter = request.query_params.get("payment_status", "").strip()

        serializer = self.get_serializer(qs, many=True)
        rows = serializer.data
        if billing_filter:
            rows = [r for r in rows if r["billing_status"] == billing_filter]
        if payment_filter:
            rows = [r for r in rows if r["payment_status"] == payment_filter]

        return Response({"count": len(rows), "results": rows})

    def perform_create(self, serializer):
        booking = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="Booking",
            object_id=booking.id,
            object_repr=str(booking),
            changes={"status": booking.status, "agreed_value": str(booking.agreed_value)},
            request=self.request,
        )

    def perform_update(self, serializer):
        booking = serializer.save()
        log_audit_event(
            user=self.request.user,
            action="UPDATE",
            model_name="Booking",
            object_id=booking.id,
            object_repr=str(booking),
            request=self.request,
        )

    def perform_destroy(self, instance):
        if not self.request.user.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER):
            raise PermissionDenied("Only Manager or Admin can delete bookings.")
        if instance.status in (BookingStatus.CONFIRMED, BookingStatus.CHECKED_IN, BookingStatus.CHECKED_OUT):
            raise ValidationError(
                f"Confirmed, checked-in, or completed bookings cannot be deleted (status: {instance.status}). Cancel instead."
            )
        instance.deleted_at = timezone.now()
        instance.save(update_fields=["deleted_at", "updated_at"])
        log_audit_event(
            user=self.request.user,
            action="DELETE",
            model_name="Booking",
            object_id=instance.id,
            object_repr=str(instance),
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="confirm")
    def confirm(self, request, pk=None):
        booking = self.get_object()
        if booking.status not in (BookingStatus.ENQUIRY, BookingStatus.TENTATIVE):
            raise ValidationError(f"Only ENQUIRY or TENTATIVE bookings can be confirmed (current: {booking.status}).")

        with transaction.atomic():
            windows = [
                (item.resource_id, item.start_datetime, item.end_datetime)
                for item in booking.items.filter(resource__isnull=False)
            ]
            validate_resources_availability(windows, exclude_booking_id=booking.id)
            prev_status = booking.status
            booking.status = BookingStatus.CONFIRMED
            booking.updated_by = request.user
            booking.save(update_fields=["status", "updated_by", "updated_at"])
            record_booking_history(
                booking,
                action="CONFIRMED",
                actor=request.user,
                from_status=prev_status,
                to_status=BookingStatus.CONFIRMED,
                notes="Booking confirmed.",
            )

        log_audit_event(
            user=request.user,
            action="APPROVE",
            model_name="Booking",
            object_id=booking.id,
            object_repr=str(booking),
            changes={"from": prev_status, "to": BookingStatus.CONFIRMED},
            request=request,
        )
        return Response(self.get_serializer(booking).data)

    @extend_schema(request=BookingCancelSerializer)
    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        booking = self.get_object()
        if booking.status in (BookingStatus.CANCELLED, BookingStatus.CHECKED_OUT):
            raise ValidationError(f"Cannot cancel a booking in '{booking.status}' status.")

        serializer = BookingCancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data["cancellation_reason"]

        with transaction.atomic():
            prev_status = booking.status
            booking.status = BookingStatus.CANCELLED
            booking.cancellation_reason = reason
            booking.cancelled_at = timezone.now()
            booking.updated_by = request.user
            booking.save(
                update_fields=["status", "cancellation_reason", "cancelled_at", "updated_by", "updated_at"]
            )
            if prev_status == BookingStatus.CHECKED_IN:
                update_booking_resources_occupancy(booking, OccupancyStatus.AVAILABLE)
            record_booking_history(
                booking,
                action="CANCELLED",
                actor=request.user,
                from_status=prev_status,
                to_status=BookingStatus.CANCELLED,
                notes=reason,
            )

        log_audit_event(
            user=request.user,
            action="CANCEL",
            model_name="Booking",
            object_id=booking.id,
            object_repr=str(booking),
            changes={"from": prev_status, "to": BookingStatus.CANCELLED, "reason": reason},
            request=request,
        )
        return Response(self.get_serializer(booking).data)

    @extend_schema(request=BookingCheckInSerializer)
    @action(detail=True, methods=["post"], url_path="check-in")
    def check_in(self, request, pk=None):
        booking = self.get_object()
        if booking.status != BookingStatus.CONFIRMED:
            raise ValidationError(
                f"Only CONFIRMED bookings can be checked in (current: {booking.status})."
            )

        serializer = BookingCheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            windows = [
                (item.resource_id, item.start_datetime, item.end_datetime)
                for item in booking.items.filter(resource__isnull=False)
            ]
            validate_resources_availability(windows, exclude_booking_id=booking.id)

            booking.status = BookingStatus.CHECKED_IN
            booking.actual_check_in_at = timezone.now()
            booking.confirmed_guest_count = (
                serializer.validated_data.get("confirmed_guest_count") or booking.guest_count
            )
            booking.check_in_notes = serializer.validated_data.get("check_in_notes", "")
            booking.checked_in_by = request.user
            booking.updated_by = request.user
            booking.save(
                update_fields=[
                    "status",
                    "actual_check_in_at",
                    "confirmed_guest_count",
                    "check_in_notes",
                    "checked_in_by",
                    "updated_by",
                    "updated_at",
                ]
            )
            update_booking_resources_occupancy(booking, OccupancyStatus.OCCUPIED)
            record_booking_history(
                booking,
                action="CHECKED_IN",
                actor=request.user,
                from_status=BookingStatus.CONFIRMED,
                to_status=BookingStatus.CHECKED_IN,
                notes=booking.check_in_notes or "Guest checked in.",
                metadata={"confirmed_guest_count": booking.confirmed_guest_count},
            )

        log_audit_event(
            user=request.user,
            action="UPDATE",
            model_name="Booking",
            object_id=booking.id,
            object_repr=str(booking),
            changes={"action": "CHECK_IN", "confirmed_guest_count": booking.confirmed_guest_count},
            request=request,
        )
        return Response(self.get_serializer(booking).data)

    @extend_schema(request=BookingCheckOutSerializer)
    @action(detail=True, methods=["post"], url_path="check-out")
    def check_out(self, request, pk=None):
        booking = self.get_object()
        if booking.status != BookingStatus.CHECKED_IN:
            raise ValidationError(
                f"Only CHECKED_IN bookings can be checked out (current: {booking.status})."
            )

        serializer = BookingCheckOutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            booking.status = BookingStatus.CHECKED_OUT
            booking.actual_check_out_at = timezone.now()
            booking.check_out_notes = serializer.validated_data.get("check_out_notes", "")
            booking.checked_out_by = request.user
            booking.updated_by = request.user
            booking.save(
                update_fields=[
                    "status",
                    "actual_check_out_at",
                    "check_out_notes",
                    "checked_out_by",
                    "updated_by",
                    "updated_at",
                ]
            )
            update_booking_resources_occupancy(booking, OccupancyStatus.AVAILABLE)
            record_booking_history(
                booking,
                action="CHECKED_OUT",
                actor=request.user,
                from_status=BookingStatus.CHECKED_IN,
                to_status=BookingStatus.CHECKED_OUT,
                notes=booking.check_out_notes or "Guest checked out.",
            )

        log_audit_event(
            user=request.user,
            action="UPDATE",
            model_name="Booking",
            object_id=booking.id,
            object_repr=str(booking),
            changes={"action": "CHECK_OUT"},
            request=request,
        )
        return Response(self.get_serializer(booking).data)

    @action(detail=True, methods=["post"], url_path="no-show")
    def no_show(self, request, pk=None):
        booking = self.get_object()
        if booking.status not in (BookingStatus.TENTATIVE, BookingStatus.CONFIRMED):
            raise ValidationError(f"Cannot mark NO_SHOW from '{booking.status}' status.")

        prev_status = booking.status
        booking.status = BookingStatus.NO_SHOW
        booking.updated_by = request.user
        booking.save(update_fields=["status", "updated_by", "updated_at"])
        record_booking_history(
            booking,
            action="NO_SHOW",
            actor=request.user,
            from_status=prev_status,
            to_status=BookingStatus.NO_SHOW,
            notes="Marked as No Show.",
        )
        log_audit_event(
            user=request.user,
            action="UPDATE",
            model_name="Booking",
            object_id=booking.id,
            object_repr=str(booking),
            changes={"from": prev_status, "to": BookingStatus.NO_SHOW},
            request=request,
        )
        return Response(self.get_serializer(booking).data)

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    @action(detail=True, methods=["get"], url_path="ledger")
    def ledger(self, request, pk=None):
        booking = self.get_object()
        entries = booking.ledger_entries.select_related("recorded_by").all()
        return Response(
            {
                "booking_id": booking.id,
                "booking_reference": booking.booking_reference,
                "status": booking.status,
                "estimated_value": str(booking.estimated_value),
                "agreed_value": str(booking.agreed_value),
                "advance_received": str(booking.advance_received),
                "additional_received": str(booking.additional_received),
                "refunded_amount": str(booking.refunded_amount),
                "total_collected": str(booking.total_collected),
                "outstanding_amount": str(booking.outstanding_amount),
                "entries": BookingLedgerEntrySerializer(entries, many=True).data,
            }
        )

    @extend_schema(request=BookingLedgerEntrySerializer, responses=BookingLedgerEntrySerializer)
    @action(detail=True, methods=["post"], url_path="payments")
    def record_payment(self, request, pk=None):
        booking = self.get_object()
        serializer = BookingLedgerEntrySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        entry_type = serializer.validated_data["entry_type"]
        amount = serializer.validated_data["amount"]

        if entry_type in (LedgerEntryType.REFUND, LedgerEntryType.ADJUSTMENT):
            if not request.user.has_role(
                RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER, RoleCode.ACCOUNTANT
            ):
                raise PermissionDenied("Only Manager, Accountant, or Admin can record refunds/adjustments.")
            if amount > booking.total_collected:
                raise ValidationError(
                    {"amount": f"Refund amount (₹{amount}) cannot exceed total collected (₹{booking.total_collected})."}
                )

        with transaction.atomic():
            try:
                entry = BookingLedgerEntry.objects.create(
                    booking=booking,
                    recorded_by=request.user,
                    **serializer.validated_data,
                )
            except IntegrityError:
                raise ValidationError(
                    {"transaction_reference": "A payment with this method and transaction reference already exists."}
                )

            recalculate_booking_totals(booking)
            record_booking_history(
                booking,
                action=f"LEDGER_{entry_type}",
                actor=request.user,
                from_status=booking.status,
                to_status=booking.status,
                notes=f"{entry_type} of ₹{amount} via {entry.payment_method}",
            )

        log_audit_event(
            user=request.user,
            action="CREATE",
            model_name="BookingLedgerEntry",
            object_id=entry.id,
            object_repr=str(entry),
            changes={"booking": booking.booking_reference, "amount": str(amount), "type": entry_type},
            request=request,
        )
        return Response(BookingLedgerEntrySerializer(entry).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="history")
    def history(self, request, pk=None):
        booking = self.get_object()
        entries = booking.history.select_related("actor").all()
        return Response(BookingHistorySerializer(entries, many=True).data)

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    @action(detail=False, methods=["get"], url_path="dashboard")
    def dashboard(self, request):
        today = timezone.localdate()
        base_qs = Booking.objects.filter(deleted_at__isnull=True).select_related("customer")

        daily_arrivals = base_qs.filter(
            start_datetime__date=today,
            status__in=[BookingStatus.CONFIRMED, BookingStatus.TENTATIVE],
        )
        daily_departures = base_qs.filter(
            end_datetime__date=today,
            status=BookingStatus.CHECKED_IN,
        )
        current_occupancy = base_qs.filter(status=BookingStatus.CHECKED_IN)
        upcoming = base_qs.filter(
            start_datetime__date__gt=today,
            status__in=[BookingStatus.CONFIRMED, BookingStatus.TENTATIVE],
        )[:10]
        cancelled = base_qs.filter(status=BookingStatus.CANCELLED)[:10]

        resources = Resource.objects.filter(is_active=True)
        return Response(
            {
                "date": str(today),
                "counts": {
                    "daily_arrivals": daily_arrivals.count(),
                    "daily_departures": daily_departures.count(),
                    "current_checked_in": current_occupancy.count(),
                    "upcoming_confirmed": base_qs.filter(
                        start_datetime__date__gte=today, status=BookingStatus.CONFIRMED
                    ).count(),
                    "cancelled": base_qs.filter(status=BookingStatus.CANCELLED).count(),
                    "resources_total": resources.count(),
                    "resources_occupied": resources.filter(occupancy_status=OccupancyStatus.OCCUPIED).count(),
                    "resources_maintenance": resources.filter(
                        occupancy_status=OccupancyStatus.MAINTENANCE
                    ).count(),
                },
                "daily_arrivals": BookingSerializer(daily_arrivals[:10], many=True).data,
                "daily_departures": BookingSerializer(daily_departures[:10], many=True).data,
                "current_occupancy": BookingSerializer(current_occupancy[:10], many=True).data,
                "upcoming_bookings": BookingSerializer(upcoming, many=True).data,
                "cancelled_bookings": BookingSerializer(cancelled, many=True).data,
            }
        )

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    @action(detail=False, methods=["get"], url_path="calendar")
    def calendar(self, request):
        view_mode = request.query_params.get("view", "monthly")
        date_str = request.query_params.get("date")
        anchor = parse_date(date_str) if date_str else timezone.localdate()
        if not anchor:
            anchor = timezone.localdate()

        if view_mode == "daily":
            range_start_date = anchor
            range_end_date = anchor
        elif view_mode == "weekly":
            range_start_date = anchor - timedelta(days=anchor.weekday())
            range_end_date = range_start_date + timedelta(days=6)
        else:
            range_start_date = anchor.replace(day=1)
            next_month = (range_start_date + timedelta(days=32)).replace(day=1)
            range_end_date = next_month - timedelta(days=1)

        tz = timezone.get_current_timezone()
        range_start = timezone.make_aware(datetime.combine(range_start_date, time.min), tz)
        range_end = timezone.make_aware(datetime.combine(range_end_date, time.max), tz)

        bookings = (
            Booking.objects.filter(
                deleted_at__isnull=True,
                start_datetime__lt=range_end,
                end_datetime__gt=range_start,
            )
            .exclude(status=BookingStatus.CANCELLED)
            .select_related("customer")
            .prefetch_related("items__resource")
        )
        blocks = ResourceBlock.objects.filter(
            is_active=True,
            start_datetime__lt=range_end,
            end_datetime__gt=range_start,
        ).select_related("resource")

        return Response(
            {
                "view": view_mode,
                "start_date": str(range_start_date),
                "end_date": str(range_end_date),
                "bookings": BookingSerializer(bookings, many=True).data,
                "resource_blocks": ResourceBlockSerializer(blocks, many=True).data,
            }
        )


class ResourceAvailabilityView(APIView):
    """Check availability of all active cottages, tents, halls, and lawns for a date/time window."""

    permission_classes = [IsStaffOrAbove]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        start_str = request.query_params.get("start_datetime")
        end_str = request.query_params.get("end_datetime")
        resource_type = request.query_params.get("resource_type")

        if not start_str or not end_str:
            raise ValidationError("Both start_datetime and end_datetime query parameters are required.")

        start_dt = parse_datetime(start_str)
        end_dt = parse_datetime(end_str)
        if not start_dt or not end_dt or end_dt <= start_dt:
            raise ValidationError("Invalid start_datetime or end_datetime.")

        if timezone.is_naive(start_dt):
            start_dt = timezone.make_aware(start_dt, timezone.get_current_timezone())
        if timezone.is_naive(end_dt):
            end_dt = timezone.make_aware(end_dt, timezone.get_current_timezone())

        resources = Resource.objects.filter(is_active=True).select_related("service")
        if resource_type:
            resources = resources.filter(resource_type=resource_type)

        results = []
        for res in resources:
            is_available = True
            reason = ""
            if res.occupancy_status == OccupancyStatus.MAINTENANCE:
                is_available = False
                reason = "Under maintenance"
            else:
                block = ResourceBlock.objects.filter(
                    resource=res,
                    is_active=True,
                    start_datetime__lt=end_dt,
                    end_datetime__gt=start_dt,
                ).first()
                if block:
                    is_available = False
                    reason = f"Blocked: {block.reason}"
                else:
                    conflict = (
                        BookingItem.objects.filter(
                            resource=res,
                            booking__deleted_at__isnull=True,
                            booking__status__in=ACTIVE_RESERVATION_STATUSES,
                            start_datetime__lt=end_dt,
                            end_datetime__gt=start_dt,
                        )
                        .select_related("booking")
                        .first()
                    )
                    if conflict:
                        is_available = False
                        reason = f"Reserved ({conflict.booking.booking_reference})"

            results.append(
                {
                    "id": res.id,
                    "code": res.code,
                    "name": res.name,
                    "resource_type": res.resource_type,
                    "capacity": res.capacity,
                    "base_rate": str(res.base_rate),
                    "occupancy_status": res.occupancy_status,
                    "service": res.service_id,
                    "service_category": res.service.category_id if res.service_id else None,
                    "is_available": is_available,
                    "conflict_reason": reason,
                }
            )

        return Response({"start_datetime": start_dt.isoformat(), "end_datetime": end_dt.isoformat(), "resources": results})


class ResourceMaintenanceView(APIView):
    """Toggle a resource between AVAILABLE and MAINTENANCE (Manager/Admin only)."""

    permission_classes = [IsManagerOrAbove]

    @extend_schema(request=OpenApiTypes.OBJECT, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, pk):
        resource = get_object_or_404(Resource, pk=pk)
        new_status = request.data.get("occupancy_status")
        notes = request.data.get("notes", resource.notes)

        if new_status not in (OccupancyStatus.AVAILABLE, OccupancyStatus.MAINTENANCE):
            raise ValidationError("occupancy_status must be AVAILABLE or MAINTENANCE.")
        if resource.occupancy_status == OccupancyStatus.OCCUPIED and new_status == OccupancyStatus.MAINTENANCE:
            raise ValidationError("Cannot put an OCCUPIED resource into maintenance. Check out first.")

        prev_status = resource.occupancy_status
        resource.occupancy_status = new_status
        resource.notes = notes
        resource.save(update_fields=["occupancy_status", "notes", "updated_at"])

        log_audit_event(
            user=request.user,
            action="UPDATE",
            model_name="Resource",
            object_id=resource.id,
            object_repr=str(resource),
            changes={"before": prev_status, "after": new_status, "notes": notes},
            request=request,
        )
        return Response(
            {
                "id": resource.id,
                "name": resource.name,
                "occupancy_status": resource.occupancy_status,
                "notes": resource.notes,
            }
        )


class ResourceBlockViewSet(viewsets.ModelViewSet):
    """Manage scheduled maintenance or hold blocks on cottages, tents, halls, and lawns."""

    queryset = ResourceBlock.objects.select_related("resource").all()
    serializer_class = ResourceBlockSerializer
    permission_classes = [ReadAllStaffWriteManagerOrAbove]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["resource", "is_active"]
    ordering_fields = ["start_datetime"]

    def perform_create(self, serializer):
        block = serializer.save(created_by=self.request.user)
        log_audit_event(
            user=self.request.user,
            action="CREATE",
            model_name="ResourceBlock",
            object_id=block.id,
            object_repr=str(block),
            request=self.request,
        )
