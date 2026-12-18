from decimal import Decimal
from django.db import transaction
from rest_framework import serializers

from apps.accounts.models import RoleCode
from apps.core.audit import log_audit_event
from apps.core.models import BusinessProfile, FinancialYear
from apps.customers.serializers import CustomerSerializer
from apps.gst.billing_rules import validate_billing_rule
from apps.gst.engine import calculate_line_gst, find_applicable_approved_rule
from apps.gst.models import GSTConfiguration, PlaceOfSupplyRule

from .models import (
    Invoice,
    InvoiceItem,
    InvoiceStatus,
    InvoiceTaxSnapshot,
    InvoiceTemplateConfig,
    InvoiceType,
    PriceAuditLog,
)
from .services import generate_draft_reference, recalculate_invoice_totals


class InvoiceItemInputSerializer(serializers.ModelSerializer):
    gst_configuration = serializers.IntegerField(required=False, write_only=True)
    place_of_supply_rule = serializers.ChoiceField(
        choices=PlaceOfSupplyRule.choices,
        required=False,
        default=PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        write_only=True,
    )

    class Meta:
        model = InvoiceItem
        fields = [
            "id",
            "service",
            "service_category",
            "booking_item",
            "gst_configuration",
            "place_of_supply_rule",
            "gst_rule_version",
            "description",
            "item_code",
            "sac_code",
            "quantity",
            "unit_price",
            "original_unit_price",
            "is_price_overridden",
            "discount_amount",
            "is_tax_inclusive",
            "taxable_value",
            "gst_rate",
            "cgst_rate",
            "cgst_amount",
            "sgst_rate",
            "sgst_amount",
            "igst_rate",
            "igst_amount",
            "line_total",
            "itc_eligible",
            "is_tax_overridden",
            "tax_override_reason",
            "supply_confirmation_reason",
        ]
        read_only_fields = [
            "id",
            "gst_rule_version",
            "taxable_value",
            "cgst_rate",
            "cgst_amount",
            "sgst_rate",
            "sgst_amount",
            "igst_rate",
            "igst_amount",
            "line_total",
        ]


class InvoiceTaxSnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceTaxSnapshot
        fields = [
            "business_gstin",
            "business_state_code",
            "customer_gstin",
            "place_of_supply_state_code",
            "supply_type",
            "rules_snapshot",
            "created_at",
        ]


class InvoiceSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_mobile = serializers.CharField(source="customer.mobile", read_only=True)
    customer_gstin = serializers.CharField(source="customer.gstin", read_only=True)
    customer_address = serializers.SerializerMethodField()
    template_config = serializers.SerializerMethodField()
    new_customer = CustomerSerializer(write_only=True, required=False)
    booking_reference = serializers.CharField(source="booking.booking_reference", read_only=True, default=None)
    items = InvoiceItemInputSerializer(many=True)
    tax_snapshot = InvoiceTaxSnapshotSerializer(read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "draft_reference",
            "invoice_type",
            "parent_invoice",
            "financial_year",
            "customer",
            "new_customer",
            "customer_name",
            "customer_mobile",
            "customer_gstin",
            "customer_address",
            "template_config",
            "booking",
            "booking_reference",
            "status",
            "invoice_date",
            "due_date",
            "place_of_supply_state",
            "place_of_supply_state_code",
            "supply_type",
            "subtotal_amount",
            "discount_amount",
            "taxable_amount",
            "cgst_amount",
            "sgst_amount",
            "igst_amount",
            "round_off_amount",
            "grand_total",
            "amount_in_words",
            "advance_received",
            "paid_amount",
            "balance_due",
            "payment_mode_summary",
            "notes",
            "terms_and_conditions",
            "cancellation_reason",
            "cancelled_at",
            "issued_at",
            "items",
            "tax_snapshot",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "invoice_number",
            "draft_reference",
            "status",
            "supply_type",
            "subtotal_amount",
            "discount_amount",
            "taxable_amount",
            "cgst_amount",
            "sgst_amount",
            "igst_amount",
            "round_off_amount",
            "grand_total",
            "amount_in_words",
            "paid_amount",
            "balance_due",
            "cancellation_reason",
            "cancelled_at",
            "issued_at",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "financial_year": {"required": False},
            "customer": {"required": False},
        }

    def get_customer_address(self, obj):
        c = obj.customer
        parts = [p for p in [c.address, c.city, c.state] if p]
        return ", ".join(parts)

    def get_template_config(self, obj):
        request = self.context.get("request")
        if obj.template_snapshot:
            snap = dict(obj.template_snapshot)
            if request is not None:
                for key in ("logo_url", "signature_image_url"):
                    val = snap.get(key)
                    if val and val.startswith("/"):
                        snap[key] = request.build_absolute_uri(val)
            return snap
        return InvoiceTemplateConfig.get_active().to_snapshot(request=request)

    def validate(self, attrs):
        if self.instance and self.instance.status != InvoiceStatus.DRAFT:
            raise serializers.ValidationError(
                f"Issued/finalized invoices cannot be edited (status: {self.instance.status}). Use Cancel or Credit/Debit Note."
            )
        if not self.instance and not attrs.get("customer") and not attrs.get("new_customer"):
            raise serializers.ValidationError(
                {"customer": "Either an existing customer ID or new_customer details must be provided."}
            )
        return attrs

    def _create_calculated_items(self, invoice: Invoice, items_data: list[dict], biz_state_code: str):
        customer = invoice.customer
        explicit_pos = invoice.place_of_supply_state_code or None
        resolved_supply_type = invoice.supply_type
        request = self.context.get("request")
        actor = request.user if request else None

        for item in items_data:
            config = None
            config_id = item.pop("gst_configuration", None)
            pos_rule = item.pop("place_of_supply_rule", PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE)
            if config_id:
                config = GSTConfiguration.objects.filter(pk=config_id).first()

            svc_cat = item.get("service_category")
            if svc_cat and item.get("service") and svc_cat.id != item["service"].category_id:
                raise serializers.ValidationError({"items": "Service and GST category must match."})
            if not svc_cat and item.get("service"):
                svc_cat = item["service"].category

            sac = item.get("sac_code", "")
            if not sac and item.get("service"):
                sac = item["service"].sac_code

            is_overridden = item.get("is_tax_overridden", False)
            override_reason = item.get("tax_override_reason", "").strip()
            if is_overridden:
                if item.get("gst_rate") is None:
                    raise serializers.ValidationError({"items": "Enter the reviewed GST rate for a tax override."})
                if actor and not actor.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER):
                    raise serializers.ValidationError(
                        {"items": "Only Manager or Admin can override tax classification."}
                    )
                if not override_reason:
                    raise serializers.ValidationError(
                        {"items": "A mandatory reason is required when overriding tax classification."}
                    )

            rule = find_applicable_approved_rule(
                configuration=config,
                service_category_id=svc_cat.id if svc_cat else None,
                sac_code=sac,
                unit_price=item.get("unit_price", Decimal("0.00")),
                as_of_date=invoice.invoice_date,
            )

            validate_billing_rule(
                rule, category_id=svc_cat.id if svc_cat else None, actor=actor,
                reason=item.get("supply_confirmation_reason", ""), override=is_overridden,
            )
            calc = calculate_line_gst(
                quantity=item.get("quantity", Decimal("1.00")),
                unit_price=item.get("unit_price", Decimal("0.00")),
                discount_amount=item.get("discount_amount", Decimal("0.00")),
                gst_rate=item.get("gst_rate") if (is_overridden or rule is None) else None,
                is_tax_inclusive=item.get("is_tax_inclusive", False),
                business_state_code=biz_state_code,
                customer_state_code=customer.state_code,
                customer_gstin=customer.gstin or "",
                explicit_place_of_supply=explicit_pos,
                place_of_supply_rule=pos_rule,
                sac_code=sac,
                itc_eligible=item.get("itc_eligible", False),
                rule_version=None if is_overridden else rule,
            )
            resolved_supply_type = calc.supply_type

            svc_obj = item.get("service")
            resolved_item_code = (item.get("item_code") or (svc_obj.code if svc_obj else "")).strip()
            submitted_price = Decimal(item.get("unit_price", Decimal("0.00")))
            explicit_price_override = bool(item.get("is_price_overridden", False))
            is_price_overridden = explicit_price_override
            original_price = None
            if explicit_price_override:
                if actor and not actor.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER):
                    raise serializers.ValidationError(
                        {"items": "Only Manager or Admin can override default service price."}
                    )
                original_price = svc_obj.base_price if svc_obj is not None else submitted_price
            elif svc_obj is not None and submitted_price != svc_obj.base_price:
                if not actor or not actor.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER):
                    raise serializers.ValidationError({"items": "Only a manager or administrator can change a service price."})
                is_price_overridden = True
                original_price = svc_obj.base_price

            created_item = InvoiceItem.objects.create(
                invoice=invoice,
                service=svc_obj,
                service_category=svc_cat,
                booking_item=item.get("booking_item"),
                gst_rule_version=None if is_overridden else rule,
                description=item["description"],
                item_code=resolved_item_code,
                sac_code=calc.sac_code,
                quantity=item.get("quantity", Decimal("1.00")),
                unit_price=submitted_price,
                original_unit_price=original_price,
                is_price_overridden=is_price_overridden,
                discount_amount=item.get("discount_amount", Decimal("0.00")),
                is_tax_inclusive=item.get("is_tax_inclusive", False),
                taxable_value=calc.taxable_value,
                gst_rate=calc.gst_rate,
                cgst_rate=calc.cgst_rate,
                cgst_amount=calc.cgst_amount,
                sgst_rate=calc.sgst_rate,
                sgst_amount=calc.sgst_amount,
                igst_rate=calc.igst_rate,
                igst_amount=calc.igst_amount,
                line_total=calc.line_total,
                itc_eligible=calc.itc_eligible,
                is_tax_overridden=is_overridden,
                tax_override_reason=override_reason,
                supply_confirmation_reason=item.get("supply_confirmation_reason", ""),
            )
            if is_price_overridden:
                PriceAuditLog.objects.create(
                    invoice=invoice,
                    invoice_item=created_item,
                    service=svc_obj,
                    item_code=resolved_item_code,
                    default_price=original_price,
                    overridden_price=submitted_price,
                    reason=override_reason or "Manual price override on invoice",
                    changed_by=actor,
                )
                if actor:
                    log_audit_event(
                        user=actor,
                        action="UPDATE",
                        model_name="PriceAuditLog",
                        object_id=created_item.id,
                        object_repr=f"{resolved_item_code}: {original_price} -> {submitted_price}",
                        changes={
                            "item_code": resolved_item_code,
                            "default_price": str(original_price),
                            "overridden_price": str(submitted_price),
                        },
                        request=request,
                    )
            if is_overridden and actor:
                log_audit_event(
                    user=actor,
                    action="UPDATE",
                    model_name="InvoiceItem",
                    object_id=created_item.id,
                    object_repr=str(created_item),
                    changes={"tax_override_reason": override_reason, "gst_rate": str(calc.gst_rate)},
                    request=request,
                )

        if invoice.supply_type != resolved_supply_type:
            invoice.supply_type = resolved_supply_type
            invoice.save(update_fields=["supply_type"])

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items", [])
        new_customer_data = validated_data.pop("new_customer", None)
        request = self.context.get("request")
        actor = request.user if request else None

        if new_customer_data and not validated_data.get("customer"):
            cust_ser = CustomerSerializer(data=new_customer_data)
            cust_ser.is_valid(raise_exception=True)
            validated_data["customer"] = cust_ser.save()

        booking = validated_data.get("booking")
        if booking is not None:
            from apps.bookings.models import Booking, BookingStatus
            from django.db.models import Sum

            locked_booking = Booking.objects.select_for_update().get(pk=booking.pk)
            if validated_data["customer"].id != locked_booking.customer_id:
                raise serializers.ValidationError({"customer": "Customer must match the selected booking."})
            if locked_booking.status in (BookingStatus.CANCELLED, BookingStatus.NO_SHOW):
                raise serializers.ValidationError(
                    {"booking": f"Cannot generate an invoice for a {locked_booking.status} booking."}
                )

            allow_additional = bool(
                request and str(request.data.get("allow_additional", "")).lower() in ("true", "1")
            )
            active_invoices = Invoice.objects.filter(
                booking=locked_booking,
                deleted_at__isnull=True,
                invoice_type=InvoiceType.TAX_INVOICE,
            ).exclude(status=InvoiceStatus.CANCELLED)

            if active_invoices.exists() and not allow_additional:
                existing = active_invoices.first()
                raise serializers.ValidationError(
                    {
                        "booking": (
                            f"Booking {locked_booking.booking_reference} already has an active invoice "
                            f"({existing.invoice_number or existing.draft_reference}). "
                            "Open the existing invoice instead of creating a duplicate."
                        )
                    }
                )

            if "advance_received" not in validated_data:
                already_applied = (
                    active_invoices.aggregate(total=Sum("advance_received"))["total"]
                    or Decimal("0.00")
                )
                remaining_adv = max(
                    Decimal("0.00"), locked_booking.advance_received - already_applied
                )
                validated_data["advance_received"] = remaining_adv

        if not validated_data.get("financial_year"):
            fy = FinancialYear.objects.filter(is_active=True).first()
            if not fy:
                raise serializers.ValidationError({"financial_year": "No active financial year configured."})
            validated_data["financial_year"] = fy

        profile = BusinessProfile.objects.filter(is_active=True).first()
        biz_state_code = profile.state_code if profile else "27"

        validated_data["draft_reference"] = generate_draft_reference()
        validated_data["status"] = InvoiceStatus.DRAFT
        validated_data["created_by"] = actor
        invoice = Invoice.objects.create(**validated_data)

        self._create_calculated_items(invoice, items_data, biz_state_code)
        return recalculate_invoice_totals(invoice)

    @transaction.atomic
    def update(self, instance, validated_data):
        items_data = validated_data.pop("items", None)
        validated_data.pop("new_customer", None)
        profile = BusinessProfile.objects.filter(is_active=True).first()
        biz_state_code = profile.state_code if profile else "27"

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if items_data is not None:
            instance.items.all().delete()
            self._create_calculated_items(instance, items_data, biz_state_code)

        return recalculate_invoice_totals(instance)


class InvoiceCancelSerializer(serializers.Serializer):
    cancellation_reason = serializers.CharField(min_length=3)


class FromBookingSerializer(serializers.Serializer):
    supply_confirmations = serializers.DictField(
        child=serializers.CharField(max_length=255, min_length=3), required=False, default=dict
    )
    booking_id = serializers.IntegerField()
    booking_item_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        allow_empty=True,
    )
    advance_received = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, default=Decimal("0.00")
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class InvoiceTemplateConfigSerializer(serializers.ModelSerializer):
    logo_url = serializers.SerializerMethodField()
    signature_image_url = serializers.SerializerMethodField()

    class Meta:
        model = InvoiceTemplateConfig
        exclude = ["logo", "signature_image"]

    def _abs_url(self, field):
        if not field:
            return None
        request = self.context.get("request")
        url = field.url
        return request.build_absolute_uri(url) if request is not None else url

    def get_logo_url(self, obj):
        return self._abs_url(obj.logo)

    def get_signature_image_url(self, obj):
        return self._abs_url(obj.signature_image)
