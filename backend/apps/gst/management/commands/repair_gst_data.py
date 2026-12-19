"""Controlled, non-destructive GST master, service master, and historical link repair."""
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.billing.models import InvoiceItem, InvoiceStatus
from apps.bookings.models import BookingItem
from apps.catalog.models import Service
from apps.gst.engine import find_applicable_approved_rule
from apps.gst.models import GSTConfiguration, GSTRuleVersion, RuleApprovalStatus

EXACT_SUPPLIED_RATES = {
    "COTTAGE_UPTO_7500": {
        "gst_rate": Decimal("5.00"),
        "cgst_rate": Decimal("2.50"),
        "sgst_rate": Decimal("2.50"),
        "igst_rate": Decimal("5.00"),
        "min_rate": None,
        "max_rate": Decimal("7500.00"),
        "rate_group": "ACCOMMODATION",
        "itc_eligible": False,
    },
    "COTTAGE_ABOVE_7500": {
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": Decimal("7500.01"),
        "max_rate": None,
        "rate_group": "ACCOMMODATION",
        "itc_eligible": True,
    },
    "RESTAURANT_FOOD": {
        "gst_rate": Decimal("5.00"),
        "cgst_rate": Decimal("2.50"),
        "sgst_rate": Decimal("2.50"),
        "igst_rate": Decimal("5.00"),
        "min_rate": None,
        "max_rate": None,
        "rate_group": "",
        "itc_eligible": False,
    },
    "OUTDOOR_CATERING": {
        "gst_rate": Decimal("5.00"),
        "cgst_rate": Decimal("2.50"),
        "sgst_rate": Decimal("2.50"),
        "igst_rate": Decimal("5.00"),
        "min_rate": None,
        "max_rate": None,
        "rate_group": "",
        "itc_eligible": False,
    },
    "HALL_BOOKING": {
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "rate_group": "",
        "itc_eligible": True,
    },
    "HALL_CATERING_PKG": {
        "gst_rate": Decimal("5.00"),
        "cgst_rate": Decimal("2.50"),
        "sgst_rate": Decimal("2.50"),
        "igst_rate": Decimal("5.00"),
        "min_rate": None,
        "max_rate": None,
        "rate_group": "",
        "itc_eligible": False,
    },
    "EVENT_MANAGEMENT": {
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "rate_group": "",
        "itc_eligible": True,
    },
    "DECORATION_SERVICES": {
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "rate_group": "",
        "itc_eligible": True,
    },
    "ENTERTAINMENT_ACTIVITIES": {
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "rate_group": "",
        "itc_eligible": True,
    },
}


class Command(BaseCommand):
    help = "Verify & repair GST Master, Service Master defaults, and missing BookingItem service links without altering finalized invoice amounts."

    def add_arguments(self, parser):
        parser.add_argument(
            "--backfill-links",
            action="store_true",
            help="Safely backfill missing service/category/code links on InvoiceItem from booking_item/resource without modifying financial totals.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        fixed_rules = 0
        fixed_groups = 0
        for code, spec in EXACT_SUPPLIED_RATES.items():
            cfg = GSTConfiguration.objects.filter(code=code).first()
            if not cfg:
                self.stdout.write(self.style.WARNING(f"Missing GSTConfiguration: {code}"))
                continue
            if cfg.rate_group != spec["rate_group"]:
                cfg.rate_group = spec["rate_group"]
                cfg.save(update_fields=["rate_group", "updated_at"])
                fixed_groups += 1
            active_rule = (
                cfg.rule_versions.filter(approval_status=RuleApprovalStatus.APPROVED)
                .order_by("-effective_from", "-version_number")
                .first()
            )
            needs_new = (
                active_rule is None
                or active_rule.gst_rate != spec["gst_rate"]
                or active_rule.cgst_rate != spec["cgst_rate"]
                or active_rule.sgst_rate != spec["sgst_rate"]
                or active_rule.unit_rate_threshold_min != spec["min_rate"]
                or active_rule.unit_rate_threshold_max != spec["max_rate"]
            )
            if needs_new:
                cfg.rule_versions.filter(approval_status=RuleApprovalStatus.APPROVED).update(
                    approval_status=RuleApprovalStatus.RETIRED
                )
                next_ver = (cfg.rule_versions.order_by("-version_number").values_list("version_number", flat=True).first() or 0) + 1
                GSTRuleVersion.objects.create(
                    configuration=cfg,
                    version_number=next_ver,
                    gst_rate=spec["gst_rate"],
                    cgst_rate=spec["cgst_rate"],
                    sgst_rate=spec["sgst_rate"],
                    igst_rate=spec["igst_rate"],
                    unit_rate_threshold_min=spec["min_rate"],
                    unit_rate_threshold_max=spec["max_rate"],
                    itc_eligible=spec["itc_eligible"],
                    effective_from=date(2026, 4, 1),
                    approval_status=RuleApprovalStatus.APPROVED,
                    legal_reference="User-provided GST configuration table",
                )
                fixed_rules += 1

        synced_services = 0
        for svc in Service.objects.select_related("category").all():
            rule = find_applicable_approved_rule(
                service_category_id=svc.category_id,
                sac_code=svc.sac_code,
                unit_price=svc.base_price,
                as_of_date=today,
            )
            if rule:
                fields = []
                if svc.default_gst_rate != rule.gst_rate:
                    svc.default_gst_rate = rule.gst_rate
                    fields.append("default_gst_rate")
                if not svc.sac_code and rule.configuration.sac_code:
                    svc.sac_code = rule.configuration.sac_code
                    fields.append("sac_code")
                if fields:
                    svc.save(update_fields=[*fields, "updated_at"])
                    synced_services += 1

        fixed_booking_items = 0
        for bi in BookingItem.objects.select_related("resource").filter(service__isnull=True, resource__service__isnull=False):
            bi.service = bi.resource.service
            bi.save(update_fields=["service"])
            fixed_booking_items += 1

        backfilled_inv_items = 0
        if options["backfill_links"]:
            items = InvoiceItem.objects.select_related(
                "booking_item__service", "booking_item__resource__service", "service"
            ).all()
            for it in items:
                svc = it.service
                if not svc and it.booking_item_id:
                    svc = it.booking_item.service or (
                        it.booking_item.resource.service if it.booking_item.resource_id else None
                    )
                if not svc:
                    continue
                fields = []
                if it.service_id is None:
                    it.service = svc
                    fields.append("service")
                if it.service_category_id is None:
                    it.service_category_id = svc.category_id
                    fields.append("service_category")
                if not it.item_code:
                    it.item_code = svc.code
                    fields.append("item_code")
                if not it.sac_code and svc.sac_code:
                    it.sac_code = svc.sac_code
                    fields.append("sac_code")
                if fields:
                    it.save(update_fields=fields)
                    backfilled_inv_items += 1

        unresolved = (
            InvoiceItem.objects.filter(
                invoice__deleted_at__isnull=True,
                taxable_value__gt=0,
                gst_rate=0,
                gst_rule_version__isnull=True,
                is_tax_overridden=False,
            )
            .exclude(invoice__status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
            .count()
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Done: rules_fixed={fixed_rules}, groups_fixed={fixed_groups}, "
                f"services_synced={synced_services}, booking_items_linked={fixed_booking_items}, "
                f"invoice_links_backfilled={backfilled_inv_items}, unresolved_historical_items={unresolved}"
            )
        )
