from datetime import date
from decimal import Decimal
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalog.models import ServiceCategory
from apps.gst.models import (
    GSTConfiguration,
    GSTRuleVersion,
    PlaceOfSupplyRule,
    RuleApprovalStatus,
    SupplyClassification,
)


PROPOSED_CATEGORIES = [
    {
        "code": "COTTAGE_UPTO_7500",
        "name": "Cottage Accommodation (Up to ₹7,500/day)",
        "sac_code": "996311",
        "gst_rate": Decimal("5.00"),
        "cgst_rate": Decimal("2.50"),
        "sgst_rate": Decimal("2.50"),
        "igst_rate": Decimal("5.00"),
        "max_rate": Decimal("7500.00"),
        "min_rate": None,
        "itc_eligible": False,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Proposed initial config: Accommodation up to ₹7,500/unit/day. Verify current GST notification before approval.",
    },
    {
        "code": "COTTAGE_ABOVE_7500",
        "name": "Cottage Accommodation (Above ₹7,500/day)",
        "sac_code": "996311",
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": Decimal("7500.01"),
        "max_rate": None,
        "itc_eligible": True,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Proposed initial config: Accommodation above ₹7,500/unit/day.",
    },
    {
        "code": "TENT_ACCOM",
        "name": "Tent Accommodation",
        "sac_code": "996311",
        "gst_rate": Decimal("5.00"),
        "cgst_rate": Decimal("2.50"),
        "sgst_rate": Decimal("2.50"),
        "igst_rate": Decimal("5.00"),
        "min_rate": None,
        "max_rate": Decimal("7500.00"),
        "itc_eligible": False,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Configurable tent accommodation rate; verify slab and specified-premises status.",
    },
    {
        "code": "RESTAURANT_FOOD",
        "name": "Restaurant Food",
        "sac_code": "996331",
        "gst_rate": Decimal("5.00"),
        "cgst_rate": Decimal("2.50"),
        "sgst_rate": Decimal("2.50"),
        "igst_rate": Decimal("5.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": False,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Proposed 5% without ITC if not a specified premises (room tariff > ₹7,500).",
    },
    {
        "code": "OUTDOOR_CATERING",
        "name": "Outdoor Catering",
        "sac_code": "996337",
        "gst_rate": Decimal("5.00"),
        "cgst_rate": Decimal("2.50"),
        "sgst_rate": Decimal("2.50"),
        "igst_rate": Decimal("5.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": False,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Proposed 5% without ITC subject to applicable GST conditions.",
    },
    {
        "code": "HALL_BOOKING",
        "name": "Hall Booking (Rental Only)",
        "sac_code": "997212",
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": True,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Hall rental only.",
    },
    {
        "code": "LAWN_BOOKING",
        "name": "Lawn Booking",
        "sac_code": "997212",
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": True,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Configurable lawn rental rate.",
    },
    {
        "code": "HALL_CATERING_PKG",
        "name": "Hall + Catering Package",
        "sac_code": "996337",
        "gst_rate": Decimal("5.00"),
        "cgst_rate": Decimal("2.50"),
        "sgst_rate": Decimal("2.50"),
        "igst_rate": Decimal("5.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": False,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Hall + catering package.",
    },
    {
        "code": "EVENT_MANAGEMENT",
        "name": "Event Management",
        "sac_code": "998596",
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": True,
        "pos_rule": PlaceOfSupplyRule.RECIPIENT_LOCATION,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "B2B recipient location rule may apply under IGST Sec 12(7).",
    },
    {
        "code": "DECORATION_SERVICES",
        "name": "Decoration Services",
        "sac_code": "998599",
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": True,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Event decoration services.",
    },
    {
        "code": "ENTERTAINMENT_ACTIVITIES",
        "name": "Entertainment / Event Activities",
        "sac_code": "999699",
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": True,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Verify classification for entertainment/recreation activities.",
    },
    {
        "code": "DAY_PICNIC",
        "name": "Day Picnic Charges",
        "sac_code": "999691",
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": True,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.MIXED,
        "conditions": "Configurable day picnic package; verify bundled meals vs entry.",
    },
    {
        "code": "OTHER_ACTIVITIES",
        "name": "Other Activities",
        "sac_code": "999699",
        "gst_rate": Decimal("18.00"),
        "cgst_rate": Decimal("9.00"),
        "sgst_rate": Decimal("9.00"),
        "igst_rate": Decimal("18.00"),
        "min_rate": None,
        "max_rate": None,
        "itc_eligible": True,
        "pos_rule": PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
        "classification": SupplyClassification.TAXABLE,
        "conditions": "Configurable other agro-tourism activities.",
    },
]

SUPPLIED_RATE_CODES = {
    "COTTAGE_UPTO_7500", "COTTAGE_ABOVE_7500", "RESTAURANT_FOOD", "OUTDOOR_CATERING",
    "HALL_BOOKING", "HALL_CATERING_PKG", "EVENT_MANAGEMENT", "DECORATION_SERVICES",
    "ENTERTAINMENT_ACTIVITIES",
}


class Command(BaseCommand):
    help = "Seed the 13 proposed GST Service Categories and initial DRAFT GST rule versions."

    def add_arguments(self, parser):
        parser.add_argument(
            "--approve",
            action="store_true",
            help="Also mark newly seeded or existing DRAFT rules as APPROVED.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        approve = bool(options.get("approve"))
        if approve:
            raise CommandError("Bulk approval is disabled. Review and approve each rule through the GST API after CA verification.")
        created_count = 0
        for idx, item in enumerate(PROPOSED_CATEGORIES, start=1):
            cat, _ = ServiceCategory.objects.get_or_create(
                code=item["code"],
                defaults={"name": item["name"], "sort_order": idx},
            )
            cfg, cfg_created = GSTConfiguration.objects.get_or_create(
                code=item["code"],
                defaults={
                    "name": item["name"],
                    "service_category": cat,
                    "sac_code": item["sac_code"],
                    "supply_classification": item["classification"],
                    "place_of_supply_rule": item["pos_rule"],
                    "description": item["conditions"],
                    "rate_group": "ACCOMMODATION" if item["code"] in ("COTTAGE_UPTO_7500", "COTTAGE_ABOVE_7500", "TENT_ACCOM") else "",
                    "requires_supply_confirmation": False,
                },
            )
            if not cfg.rule_versions.exists() and item["code"] in SUPPLIED_RATE_CODES:
                GSTRuleVersion.objects.create(
                    configuration=cfg,
                    version_number=1,
                    gst_rate=item["gst_rate"],
                    cgst_rate=item["cgst_rate"],
                    sgst_rate=item["sgst_rate"],
                    igst_rate=item["igst_rate"],
                    unit_rate_threshold_min=item["min_rate"],
                    unit_rate_threshold_max=item["max_rate"],
                    itc_eligible=item["itc_eligible"],
                    itc_warning_message=(
                        ""
                        if item["itc_eligible"]
                        else "Input Tax Credit (ITC) is not available under this applicable tax scheme. Verify eligibility before claiming ITC."
                    ),
                    applicability_conditions=item["conditions"],
                    effective_from=date(2026, 4, 1),
                    approval_status=RuleApprovalStatus.APPROVED,
                    legal_reference="User-provided GST table",
                )
                created_count += 1
            elif approve:
                cfg.rule_versions.filter(approval_status=RuleApprovalStatus.DRAFT).update(
                    approval_status=RuleApprovalStatus.APPROVED
                )
        self.stdout.write(
            self.style.SUCCESS(f"Seeded {len(PROPOSED_CATEGORIES)} GST categories ({created_count} new draft rules).")
        )
