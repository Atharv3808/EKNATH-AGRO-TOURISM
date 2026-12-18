from decimal import Decimal
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from apps.catalog.models import Resource, Service
from apps.customers.models import Customer
from apps.customers.serializers import CustomerSerializer

from .models import (
    ACTIVE_RESERVATION_STATUSES,
    Booking,
    BookingHistory,
    BookingItem,
    BookingLedgerEntry,
    BookingStatus,
    LedgerEntryType,
    PaymentMethod,
    ResourceBlock,
)
from .services import (
    generate_booking_reference,
    recalculate_booking_totals,
    record_booking_history,
    validate_resources_availability,
)


class BookingItemSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True, default=None)
    service_category = serializers.IntegerField(source="service.category_id", read_only=True, default=None)
    service_category_name = serializers.CharField(source="service.category.name", read_only=True, default=None)
    resource_name = serializers.CharField(source="resource.name", read_only=True, default=None)
    resource_type = serializers.CharField(source="resource.resource_type", read_only=True, default=None)

    class Meta:
        model = BookingItem
        fields = [
            "id",
            "service",
            "service_name",
            "service_category",
            "service_category_name",
            "resource",
            "resource_name",
            "resource_type",
            "description",
            "quantity",
            "unit_price",
            "discount_amount",
            "line_total",
            "start_datetime",
            "end_datetime",
            "notes",
        ]
        read_only_fields = ["id", "line_total"]
        extra_kwargs = {
            "start_datetime": {"required": False},
            "end_datetime": {"required": False},
        }

    def validate(self, attrs):
        resource = attrs.get("resource")
        service = attrs.get("service")
        if resource and resource.service_id:
            if service and service.id != resource.service_id:
                raise serializers.ValidationError({"service": "Select the service linked to this resource, or add a separate line."})
            attrs["service"] = resource.service
        qty = attrs.get("quantity", Decimal("1.00"))
        price = attrs.get("unit_price", Decimal("0.00"))
        discount = attrs.get("discount_amount", Decimal("0.00"))
        if qty <= 0 or price < 0 or discount < 0 or discount > qty * price:
            raise serializers.ValidationError("Quantity must be positive and discount must be between zero and the line amount.")
        return attrs


class BookingLedgerEntrySerializer(serializers.ModelSerializer):
    recorded_by_email = serializers.CharField(source="recorded_by.email", read_only=True, default=None)

    class Meta:
        model = BookingLedgerEntry
        fields = [
            "id",
            "booking",
            "entry_type",
            "payment_method",
            "amount",
            "transaction_reference",
            "entry_date",
            "notes",
            "recorded_by",
            "recorded_by_email",
            "created_at",
        ]
        read_only_fields = ["id", "booking", "recorded_by", "created_at"]
        extra_kwargs = {
            "transaction_reference": {"required": False, "allow_blank": True, "default": ""},
            "entry_date": {"required": False},
        }

    def validate_amount(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value


class BookingHistorySerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = BookingHistory
        fields = [
            "id",
            "action",
            "from_status",
            "to_status",
            "notes",
            "metadata",
            "actor",
            "actor_email",
            "created_at",
        ]


class InitialAdvanceSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    transaction_reference = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="Initial advance at booking")

    def validate_amount(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Advance amount must be greater than zero.")
        return value


class BookingSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_mobile = serializers.CharField(source="customer.mobile", read_only=True)
    customer_gstin = serializers.CharField(source="customer.gstin", read_only=True)
    customer_state_code = serializers.CharField(source="customer.state_code", read_only=True)
    customer_address = serializers.SerializerMethodField()
    items = BookingItemSerializer(many=True)
    new_customer = CustomerSerializer(write_only=True, required=False)
    initial_advance = InitialAdvanceSerializer(write_only=True, required=False)
    total_collected = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    outstanding_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    billing_status = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()
    billed_amount = serializers.SerializerMethodField()
    linked_invoices = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            "id",
            "booking_reference",
            "customer",
            "new_customer",
            "customer_name",
            "customer_mobile",
            "customer_gstin",
            "customer_state_code",
            "customer_address",
            "booking_kind",
            "booking_scope",
            "status",
            "booking_date",
            "start_datetime",
            "end_datetime",
            "guest_count",
            "confirmed_guest_count",
            "special_requirements",
            "internal_notes",
            "actual_check_in_at",
            "actual_check_out_at",
            "check_in_notes",
            "check_out_notes",
            "cancellation_reason",
            "cancelled_at",
            "estimated_value",
            "agreed_value",
            "advance_received",
            "additional_received",
            "refunded_amount",
            "total_collected",
            "outstanding_amount",
            "billing_status",
            "payment_status",
            "billed_amount",
            "linked_invoices",
            "payments",
            "items",
            "initial_advance",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "booking_reference",
            "actual_check_in_at",
            "actual_check_out_at",
            "cancelled_at",
            "estimated_value",
            "advance_received",
            "additional_received",
            "refunded_amount",
            "total_collected",
            "outstanding_amount",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "customer": {"required": False},
        }

    def get_customer_address(self, obj) -> str:
        c = obj.customer
        return ", ".join(p for p in [c.address, c.city, c.state] if p)

    def _active_invoices(self, obj):
        return [
            inv
            for inv in obj.invoices.all()
            if inv.deleted_at is None and inv.status != "CANCELLED"
        ]

    def get_billed_amount(self, obj) -> str:
        total = sum((inv.grand_total for inv in self._active_invoices(obj)), Decimal("0.00"))
        return f"{total:.2f}"

    def get_billing_status(self, obj) -> str:
        active = self._active_invoices(obj)
        if not active:
            return "NOT_BILLED"
        billed = sum((inv.grand_total for inv in active), Decimal("0.00"))
        if obj.agreed_value > 0 and billed < obj.agreed_value:
            return "PARTIALLY_BILLED"
        return "FULLY_BILLED"

    def get_payment_status(self, obj) -> str:
        if obj.refunded_amount > 0 and obj.total_collected <= 0:
            return "REFUNDED"
        active = self._active_invoices(obj)
        if active:
            total_due = sum((inv.balance_due for inv in active), Decimal("0.00"))
            total_settled = sum(
                (inv.advance_received + inv.paid_amount for inv in active), Decimal("0.00")
            )
            if total_due <= 0 and total_settled > 0:
                return "PAID"
            if total_settled > 0:
                return "PARTIALLY_PAID"
            return "UNPAID"
        if obj.agreed_value > 0 and obj.outstanding_amount <= 0:
            return "PAID"
        if obj.total_collected > 0:
            return "PARTIALLY_PAID"
        return "UNPAID"

    def get_linked_invoices(self, obj) -> list[dict]:
        return [
            {
                "id": inv.id,
                "invoice_number": inv.invoice_number,
                "draft_reference": inv.draft_reference,
                "status": inv.status,
                "invoice_date": str(inv.invoice_date),
                "grand_total": str(inv.grand_total),
                "advance_received": str(inv.advance_received),
                "paid_amount": str(inv.paid_amount),
                "balance_due": str(inv.balance_due),
            }
            for inv in obj.invoices.all()
            if inv.deleted_at is None
        ]

    def get_payments(self, obj) -> list[dict]:
        return [
            {
                "id": p.id,
                "payment_reference": p.payment_reference,
                "payment_type": p.payment_type,
                "payment_method": p.payment_method,
                "amount": str(p.amount),
                "payment_date": p.payment_date.isoformat(),
                "transaction_id": p.transaction_id,
            }
            for p in obj.payments.all()
        ]

    def validate(self, attrs):
        start_dt = attrs.get("start_datetime", getattr(self.instance, "start_datetime", None))
        end_dt = attrs.get("end_datetime", getattr(self.instance, "end_datetime", None))
        if start_dt and end_dt and end_dt <= start_dt:
            raise serializers.ValidationError({"end_datetime": "End date/time must be after start date/time."})

        if not self.instance and not attrs.get("customer") and not attrs.get("new_customer"):
            raise serializers.ValidationError(
                {"customer": "Either an existing customer ID or new_customer details must be provided."}
            )

        if self.instance and self.instance.status in (
            BookingStatus.CANCELLED,
            BookingStatus.CHECKED_OUT,
            BookingStatus.NO_SHOW,
        ):
            raise serializers.ValidationError(
                f"Cannot edit a booking in '{self.instance.status}' status."
            )

        return attrs

    def _build_resource_windows(self, items_data, default_start, default_end):
        windows = []
        seen_in_same_booking = set()
        for item in items_data:
            resource = item.get("resource")
            if resource:
                res_id = resource.id if isinstance(resource, Resource) else resource
                s = item.get("start_datetime") or default_start
                e = item.get("end_datetime") or default_end
                if e <= s:
                    raise serializers.ValidationError(
                        {"items": "Item end_datetime must be after start_datetime."}
                    )
                if res_id in seen_in_same_booking:
                    raise serializers.ValidationError(
                        {"items": f"Resource ID {res_id} is added more than once in the same booking."}
                    )
                seen_in_same_booking.add(res_id)
                windows.append((res_id, s, e))
        return windows

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items", [])
        new_customer_data = validated_data.pop("new_customer", None)
        initial_advance_data = validated_data.pop("initial_advance", None)
        request = self.context.get("request")
        actor = request.user if request else None

        if new_customer_data and not validated_data.get("customer"):
            cust_serializer = CustomerSerializer(data=new_customer_data)
            cust_serializer.is_valid(raise_exception=True)
            validated_data["customer"] = cust_serializer.save()

        target_status = validated_data.get("status", BookingStatus.ENQUIRY)
        if target_status in (BookingStatus.CHECKED_IN, BookingStatus.CHECKED_OUT):
            raise serializers.ValidationError(
                {"status": "Bookings cannot be created directly as CHECKED_IN or CHECKED_OUT."}
            )

        windows = self._build_resource_windows(
            items_data,
            validated_data["start_datetime"],
            validated_data["end_datetime"],
        )
        if target_status in ACTIVE_RESERVATION_STATUSES:
            validate_resources_availability(windows)

        validated_data["booking_reference"] = generate_booking_reference()
        validated_data["created_by"] = actor
        validated_data["updated_by"] = actor
        booking = Booking.objects.create(**validated_data)

        for item in items_data:
            BookingItem.objects.create(
                booking=booking,
                service=item.get("service"),
                resource=item.get("resource"),
                description=item["description"],
                quantity=item.get("quantity", Decimal("1.00")),
                unit_price=item.get("unit_price", Decimal("0.00")),
                discount_amount=item.get("discount_amount", Decimal("0.00")),
                start_datetime=item.get("start_datetime") or booking.start_datetime,
                end_datetime=item.get("end_datetime") or booking.end_datetime,
                notes=item.get("notes", ""),
            )

        if initial_advance_data:
            try:
                BookingLedgerEntry.objects.create(
                    booking=booking,
                    entry_type=LedgerEntryType.ADVANCE,
                    payment_method=initial_advance_data["payment_method"],
                    amount=initial_advance_data["amount"],
                    transaction_reference=initial_advance_data.get("transaction_reference", ""),
                    notes=initial_advance_data.get("notes", ""),
                    recorded_by=actor,
                )
            except IntegrityError:
                raise serializers.ValidationError(
                    {"initial_advance": "Duplicate transaction reference for this payment method."}
                )

        agreed_explicit = "agreed_value" in validated_data
        recalculate_booking_totals(booking, update_agreed_if_matching=not agreed_explicit)
        record_booking_history(
            booking,
            action="CREATED",
            actor=actor,
            to_status=booking.status,
            notes=f"Created booking with {len(items_data)} item(s).",
        )
        return booking

    @transaction.atomic
    def update(self, instance, validated_data):
        items_data = validated_data.pop("items", None)
        validated_data.pop("new_customer", None)
        validated_data.pop("initial_advance", None)
        request = self.context.get("request")
        actor = request.user if request else None

        if items_data is not None and instance.invoices.exclude(status="CANCELLED").filter(deleted_at__isnull=True).exists():
            raise serializers.ValidationError({"items": "Booking items with an active invoice cannot be replaced. Cancel the invoice first."})

        new_start = validated_data.get("start_datetime", instance.start_datetime)
        new_end = validated_data.get("end_datetime", instance.end_datetime)

        if items_data is not None:
            windows = self._build_resource_windows(items_data, new_start, new_end)
        else:
            windows = [
                (item.resource_id, new_start, new_end)
                for item in instance.items.filter(resource__isnull=False)
            ]

        if instance.status in ACTIVE_RESERVATION_STATUSES:
            validate_resources_availability(windows, exclude_booking_id=instance.id)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.updated_by = actor
        instance.save()

        if items_data is not None:
            instance.items.all().delete()
            for item in items_data:
                BookingItem.objects.create(
                    booking=instance,
                    service=item.get("service"),
                    resource=item.get("resource"),
                    description=item["description"],
                    quantity=item.get("quantity", Decimal("1.00")),
                    unit_price=item.get("unit_price", Decimal("0.00")),
                    discount_amount=item.get("discount_amount", Decimal("0.00")),
                    start_datetime=item.get("start_datetime") or new_start,
                    end_datetime=item.get("end_datetime") or new_end,
                    notes=item.get("notes", ""),
                )

        agreed_explicit = "agreed_value" in validated_data
        recalculate_booking_totals(instance, update_agreed_if_matching=not agreed_explicit)
        record_booking_history(
            instance,
            action="UPDATED",
            actor=actor,
            from_status=instance.status,
            to_status=instance.status,
            notes="Booking details updated.",
        )
        return instance


class BookingCancelSerializer(serializers.Serializer):
    cancellation_reason = serializers.CharField(min_length=3)


class BookingCheckInSerializer(serializers.Serializer):
    confirmed_guest_count = serializers.IntegerField(min_value=1, required=False)
    check_in_notes = serializers.CharField(required=False, allow_blank=True, default="")


class BookingCheckOutSerializer(serializers.Serializer):
    check_out_notes = serializers.CharField(required=False, allow_blank=True, default="")


class ResourceBlockSerializer(serializers.ModelSerializer):
    resource_name = serializers.CharField(source="resource.name", read_only=True)

    class Meta:
        model = ResourceBlock
        fields = [
            "id",
            "resource",
            "resource_name",
            "start_datetime",
            "end_datetime",
            "reason",
            "is_active",
            "created_by",
            "created_at",
        ]
        read_only_fields = ["id", "created_by", "created_at"]

    def get_customer_address(self, obj) -> str:
        c = obj.customer
        return ", ".join(p for p in [c.address, c.city, c.state] if p)

    def _active_invoices(self, obj):
        return [
            inv
            for inv in obj.invoices.all()
            if inv.deleted_at is None and inv.status != "CANCELLED"
        ]

    def get_billed_amount(self, obj) -> str:
        total = sum((inv.grand_total for inv in self._active_invoices(obj)), Decimal("0.00"))
        return f"{total:.2f}"

    def get_billing_status(self, obj) -> str:
        active = self._active_invoices(obj)
        if not active:
            return "NOT_BILLED"
        billed = sum((inv.grand_total for inv in active), Decimal("0.00"))
        if obj.agreed_value > 0 and billed < obj.agreed_value:
            return "PARTIALLY_BILLED"
        return "FULLY_BILLED"

    def get_payment_status(self, obj) -> str:
        if obj.refunded_amount > 0 and obj.total_collected <= 0:
            return "REFUNDED"
        active = self._active_invoices(obj)
        if active:
            total_due = sum((inv.balance_due for inv in active), Decimal("0.00"))
            total_settled = sum(
                (inv.advance_received + inv.paid_amount for inv in active), Decimal("0.00")
            )
            if total_due <= 0 and total_settled > 0:
                return "PAID"
            if total_settled > 0:
                return "PARTIALLY_PAID"
            return "UNPAID"
        if obj.agreed_value > 0 and obj.outstanding_amount <= 0:
            return "PAID"
        if obj.total_collected > 0:
            return "PARTIALLY_PAID"
        return "UNPAID"

    def get_linked_invoices(self, obj) -> list[dict]:
        return [
            {
                "id": inv.id,
                "invoice_number": inv.invoice_number,
                "draft_reference": inv.draft_reference,
                "status": inv.status,
                "invoice_date": str(inv.invoice_date),
                "grand_total": str(inv.grand_total),
                "advance_received": str(inv.advance_received),
                "paid_amount": str(inv.paid_amount),
                "balance_due": str(inv.balance_due),
            }
            for inv in obj.invoices.all()
            if inv.deleted_at is None
        ]

    def get_payments(self, obj) -> list[dict]:
        return [
            {
                "id": p.id,
                "payment_reference": p.payment_reference,
                "payment_type": p.payment_type,
                "payment_method": p.payment_method,
                "amount": str(p.amount),
                "payment_date": p.payment_date.isoformat(),
                "transaction_id": p.transaction_id,
            }
            for p in obj.payments.all()
        ]

    def validate(self, attrs):
        start_dt = attrs.get("start_datetime", getattr(self.instance, "start_datetime", None))
        end_dt = attrs.get("end_datetime", getattr(self.instance, "end_datetime", None))
        if start_dt and end_dt and end_dt <= start_dt:
            raise serializers.ValidationError({"end_datetime": "End date/time must be after start date/time."})
        return attrs
