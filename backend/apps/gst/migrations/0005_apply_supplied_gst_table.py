from datetime import date
from decimal import Decimal

from django.db import migrations
from django.db.models import Max


# Frozen copy of the supplied table. Existing invoice snapshots remain untouched.
RATES = (
    ("COTTAGE_UPTO_7500", "Room/Cottage up to ₹7,500 per day", "996311", "5", "2.5", "2.5", None, "7500"),
    ("COTTAGE_ABOVE_7500", "Room/Cottage above ₹7,500 per day", "996311", "18", "9", "9", "7500.01", None),
    ("RESTAURANT_FOOD", "Restaurant Meals", "996331", "5", "2.5", "2.5", None, None),
    ("OUTDOOR_CATERING", "Outdoor Catering", "996337", "5", "2.5", "2.5", None, None),
    ("HALL_BOOKING", "Hall Rental Only", "997212", "18", "9", "9", None, None),
    ("HALL_CATERING_PKG", "Hall + Catering", "996337", "5", "2.5", "2.5", None, None),
    ("EVENT_MANAGEMENT", "Event Management", "998596", "18", "9", "9", None, None),
    ("DECORATION_SERVICES", "Decoration Services", "998599", "18", "9", "9", None, None),
    ("ENTERTAINMENT_ACTIVITIES", "Standalone Entertainment/Event Services", "999699", "18", "9", "9", None, None),
)


def apply_supplied_table(apps, schema_editor):
    db = schema_editor.connection.alias
    Category = apps.get_model("catalog", "ServiceCategory")
    Configuration = apps.get_model("gst", "GSTConfiguration")
    Rule = apps.get_model("gst", "GSTRuleVersion")
    for code, name, sac, total, central, state, minimum, maximum in RATES:
        category, _ = Category.objects.using(db).get_or_create(code=code, defaults={"name": name})
        config, _ = Configuration.objects.using(db).get_or_create(
            code=code, defaults={"name": name, "service_category_id": category.pk, "sac_code": sac}
        )
        # The supplied categories use the specified rate without a separate confirmation step.
        config.service_category_id = category.pk
        config.supply_classification = "TAXABLE"
        config.requires_supply_confirmation = False
        if code in ("COTTAGE_UPTO_7500", "COTTAGE_ABOVE_7500"):
            config.rate_group = "COTTAGE"
        config.is_active = True
        config.save(using=db)
        previous = Rule.objects.using(db).filter(configuration_id=config.pk).order_by("-version_number").first()
        first = Rule.objects.using(db).filter(configuration_id=config.pk).order_by("effective_from").first()
        effective = first.effective_from if first else date(2026, 4, 1)
        number = (Rule.objects.using(db).filter(configuration_id=config.pk).aggregate(n=Max("version_number"))["n"] or 0) + 1
        Rule.objects.using(db).create(
            configuration_id=config.pk, version_number=number,
            gst_rate=Decimal(total), cgst_rate=Decimal(central), sgst_rate=Decimal(state),
            igst_rate=Decimal(total),
            unit_rate_threshold_min=Decimal(minimum) if minimum else None,
            unit_rate_threshold_max=Decimal(maximum) if maximum else None,
            itc_eligible=previous.itc_eligible if previous else False,
            effective_from=effective, approval_status="APPROVED",
            legal_reference="User-provided GST table",
        )

    category, _ = Category.objects.using(db).get_or_create(
        code="OTHER_ACTIVITIES", defaults={"name": "Other Classified Services"}
    )
    Configuration.objects.using(db).get_or_create(
        code="OTHER_ACTIVITIES",
        defaults={"name": "Other Classified Services", "service_category_id": category.pk, "sac_code": ""},
    )


class Migration(migrations.Migration):
    dependencies = [("gst", "0004_mark_existing_rate_groups")]
    operations = [migrations.RunPython(apply_supplied_table, migrations.RunPython.noop)]
