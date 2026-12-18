"""Create missing service codes without changing existing business prices or approving GST."""
from decimal import Decimal

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalog.models import Service, ServiceCategory, ServiceUnit
from apps.gst.models import GSTConfiguration

SERVICES = [
    ("COT001", "Cottage Accommodation", "COTTAGE_UPTO_7500", ServiceUnit.NIGHT),
    ("TENT001", "Tent Accommodation", "TENT_ACCOM", ServiceUnit.NIGHT),
    ("FOOD001", "Restaurant Meals", "RESTAURANT_FOOD", ServiceUnit.PLATE),
    ("CAT001", "Outdoor Catering", "OUTDOOR_CATERING", ServiceUnit.PLATE),
    ("HALL001", "Hall Rental", "HALL_BOOKING", ServiceUnit.EVENT),
    ("HC001", "Hall + Catering", "HALL_CATERING_PKG", ServiceUnit.EVENT),
    ("EVT001", "Event Management", "EVENT_MANAGEMENT", ServiceUnit.EVENT),
    ("DEC001", "Decoration Services", "DECORATION_SERVICES", ServiceUnit.FIXED),
    ("ACT001", "Entertainment Activities", "ENTERTAINMENT_ACTIVITIES", ServiceUnit.UNIT),
    ("PIC001", "Day Picnic Charges", "DAY_PICNIC", ServiceUnit.PLATE),
    ("LAWN001", "Lawn Booking", "LAWN_BOOKING", ServiceUnit.EVENT),
    ("OTH001", "Other Services", "OTHER_ACTIVITIES", ServiceUnit.UNIT),
]


class Command(BaseCommand):
    help = "Create missing billing master entries as inactive until prices and GST rules are reviewed."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed_gst_categories", stdout=self.stdout)
        created = 0
        for code, name, category_code, unit in SERVICES:
            category = ServiceCategory.objects.get(code=category_code)
            cfg = GSTConfiguration.objects.filter(service_category=category).first()
            _, new = Service.objects.get_or_create(code=code, defaults={
                "name": name, "description": name, "category": category, "unit": unit,
                "sac_code": cfg.sac_code if cfg else "",
                "base_price": Decimal("0.00"), "is_active": False,
            })
            created += int(new)
        self.stdout.write(self.style.SUCCESS(
            f"Created {created} inactive services. Existing records were preserved. Configure prices and approve GST before activation."
        ))
