from decimal import Decimal
from django.core.management.base import BaseCommand

from apps.catalog.models import (
    OccupancyStatus,
    Resource,
    ResourceType,
    Service,
    ServiceCategory,
    ServiceUnit,
)


SERVICES_DATA = [
    {
        "category_code": "COTTAGE_UPTO_7500",
        "code": "SVC_COTTAGE_STD",
        "name": "AC Deluxe Cottage Stay (Up to ₹7,500)",
        "description": "Twin-bed / king-bed AC agro cottage with veranda and garden view.",
        "unit": ServiceUnit.NIGHT,
        "base_price": Decimal("4500.00"),
        "weekend_price": Decimal("5500.00"),
        "sac_code": "996311",
        "default_gst_rate": Decimal("12.00"),
    },
    {
        "category_code": "COTTAGE_ABOVE_7500",
        "code": "SVC_COTTAGE_SUITE",
        "name": "Premium Family Villa Cottage (Above ₹7,500)",
        "description": "Spacious luxury family cottage suite with private patio.",
        "unit": ServiceUnit.NIGHT,
        "base_price": Decimal("8500.00"),
        "weekend_price": Decimal("9500.00"),
        "sac_code": "996311",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "TENT_ACCOM",
        "code": "SVC_TENT_CAMP",
        "name": "Garden Camping Tent Stay",
        "description": "Overnight Swiss tent accommodation with bedding and bonfire access.",
        "unit": ServiceUnit.NIGHT,
        "base_price": Decimal("2200.00"),
        "weekend_price": Decimal("2600.00"),
        "sac_code": "996311",
        "default_gst_rate": Decimal("12.00"),
    },
    {
        "category_code": "DAY_PICNIC",
        "code": "SVC_DAY_PICNIC",
        "name": "Full-Day Agro Picnic Package",
        "description": "Welcome drink, breakfast, rural lunch, evening tea, pool & lawn access.",
        "unit": ServiceUnit.PLATE,
        "base_price": Decimal("850.00"),
        "weekend_price": Decimal("950.00"),
        "sac_code": "996331",
        "default_gst_rate": Decimal("5.00"),
    },
    {
        "category_code": "RESTAURANT_FOOD",
        "code": "SVC_MAHARASHTRIAN_THALI",
        "name": "Traditional Maharashtrian Thali",
        "description": "Authentic home-style Satara veg/non-veg thali.",
        "unit": ServiceUnit.PLATE,
        "base_price": Decimal("350.00"),
        "weekend_price": None,
        "sac_code": "996331",
        "default_gst_rate": Decimal("5.00"),
    },
    {
        "category_code": "OUTDOOR_CATERING",
        "code": "SVC_BUFFET_CATERING",
        "name": "Event Buffet Catering (Per Plate)",
        "description": "Full-service banquet & outdoor pavilion buffet catering.",
        "unit": ServiceUnit.PLATE,
        "base_price": Decimal("650.00"),
        "weekend_price": Decimal("750.00"),
        "sac_code": "996334",
        "default_gst_rate": Decimal("5.00"),
    },
    {
        "category_code": "HALL_BOOKING",
        "code": "SVC_BANQUET_HALL",
        "name": "AC Banquet Hall Rental",
        "description": "Indoor chandelier banquet hall for weddings, receptions & conferences.",
        "unit": ServiceUnit.DAY,
        "base_price": Decimal("35000.00"),
        "weekend_price": Decimal("45000.00"),
        "sac_code": "997212",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "LAWN_BOOKING",
        "code": "SVC_EVENT_LAWN",
        "name": "Open-Air Event Lawn & Stage",
        "description": "Landscaped event lawn with brick-backdrop stage for up to 800 guests.",
        "unit": ServiceUnit.DAY,
        "base_price": Decimal("45000.00"),
        "weekend_price": Decimal("55000.00"),
        "sac_code": "997212",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "EVENT_MANAGEMENT",
        "code": "SVC_EVENT_MGMT",
        "name": "Complete Event Management Package",
        "description": "End-to-end wedding, birthday & corporate event coordination.",
        "unit": ServiceUnit.EVENT,
        "base_price": Decimal("25000.00"),
        "weekend_price": None,
        "sac_code": "998596",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "DECORATION_SERVICES",
        "code": "SVC_STAGE_DECOR",
        "name": "Floral & Lighting Stage Decoration",
        "description": "Custom floral mandap, entrance arch, and warm ambient lighting.",
        "unit": ServiceUnit.EVENT,
        "base_price": Decimal("18000.00"),
        "weekend_price": None,
        "sac_code": "998596",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "ENTERTAINMENT_ACTIVITIES",
        "code": "SVC_POOL_RAINDANCE",
        "name": "Swimming Pool & Rain Dance Session",
        "description": "Access to swimming pool, rain dance arena & music system.",
        "unit": ServiceUnit.HOUR,
        "base_price": Decimal("1500.00"),
        "weekend_price": Decimal("2000.00"),
        "sac_code": "999699",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "OTHER_ACTIVITIES",
        "code": "SVC_BONFIRE_TRACTOR",
        "name": "Tractor Ride & Evening Bonfire",
        "description": "Guided farm tractor tour and evening campfire setup.",
        "unit": ServiceUnit.UNIT,
        "base_price": Decimal("1200.00"),
        "weekend_price": None,
        "sac_code": "999699",
        "default_gst_rate": Decimal("18.00"),
    },
]

RESOURCES_DATA = [
    {"code": "COT-101", "name": "Cottage 101 (Sahyadri)", "type": ResourceType.COTTAGE, "svc": "SVC_COTTAGE_STD", "cap": 4, "rate": Decimal("4500.00")},
    {"code": "COT-102", "name": "Cottage 102 (Khandala)", "type": ResourceType.COTTAGE, "svc": "SVC_COTTAGE_STD", "cap": 4, "rate": Decimal("4500.00")},
    {"code": "COT-103", "name": "Cottage 103 (Palm View)", "type": ResourceType.COTTAGE, "svc": "SVC_COTTAGE_STD", "cap": 4, "rate": Decimal("4500.00")},
    {"code": "COT-201", "name": "Family Villa Suite 201", "type": ResourceType.COTTAGE, "svc": "SVC_COTTAGE_SUITE", "cap": 6, "rate": Decimal("8500.00")},
    {"code": "TNT-01", "name": "Garden Tent 01", "type": ResourceType.TENT, "svc": "SVC_TENT_CAMP", "cap": 3, "rate": Decimal("2200.00")},
    {"code": "TNT-02", "name": "Garden Tent 02", "type": ResourceType.TENT, "svc": "SVC_TENT_CAMP", "cap": 3, "rate": Decimal("2200.00")},
    {"code": "HALL-MAIN", "name": "Eknath AC Banquet Hall", "type": ResourceType.HALL, "svc": "SVC_BANQUET_HALL", "cap": 350, "rate": Decimal("35000.00")},
    {"code": "LAWN-MAIN", "name": "Grand Event Lawn & Stage", "type": ResourceType.LAWN, "svc": "SVC_EVENT_LAWN", "cap": 800, "rate": Decimal("45000.00")},
    {"code": "POOL-ZONE", "name": "Swimming Pool & Gazebo Deck", "type": ResourceType.OTHER, "svc": "SVC_POOL_RAINDANCE", "cap": 50, "rate": Decimal("1500.00")},
]

STANDARD_SERVICES_DATA = [
    {
        "category_code": "COTTAGE_UPTO_7500",
        "code": "COT001",
        "name": "Cottage Accommodation",
        "description": "Standard agro tourism cottage accommodation (per night).",
        "unit": ServiceUnit.NIGHT,
        "base_price": Decimal("4500.00"),
        "weekend_price": Decimal("5500.00"),
        "sac_code": "996311",
        "default_gst_rate": Decimal("5.00"),
    },
    {
        "category_code": "TENT_ACCOM",
        "code": "TENT001",
        "name": "Tent Accommodation",
        "description": "Agro camping tent accommodation (per night).",
        "unit": ServiceUnit.NIGHT,
        "base_price": Decimal("2200.00"),
        "weekend_price": Decimal("2600.00"),
        "sac_code": "996311",
        "default_gst_rate": Decimal("5.00"),
    },
    {
        "category_code": "DAY_PICNIC",
        "code": "PIC001",
        "name": "Day Picnic Charges",
        "description": "Day picnic package per person.",
        "unit": ServiceUnit.PLATE,
        "base_price": Decimal("850.00"),
        "weekend_price": Decimal("950.00"),
        "sac_code": "999691",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "RESTAURANT_FOOD",
        "code": "FOOD001",
        "name": "Food & Catering",
        "description": "Restaurant food & catering service (per person/plate).",
        "unit": ServiceUnit.PLATE,
        "base_price": Decimal("500.00"),
        "weekend_price": Decimal("550.00"),
        "sac_code": "996331",
        "default_gst_rate": Decimal("5.00"),
    },
    {
        "category_code": "HALL_BOOKING",
        "code": "HALL001",
        "name": "Hall Booking",
        "description": "Banquet / conference hall rental (per event).",
        "unit": ServiceUnit.EVENT,
        "base_price": Decimal("35000.00"),
        "weekend_price": Decimal("40000.00"),
        "sac_code": "997212",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "LAWN_BOOKING",
        "code": "LAWN001",
        "name": "Lawn Booking",
        "description": "Open-air event lawn booking (per event).",
        "unit": ServiceUnit.EVENT,
        "base_price": Decimal("45000.00"),
        "weekend_price": Decimal("50000.00"),
        "sac_code": "997212",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "EVENT_MANAGEMENT",
        "code": "EVT001",
        "name": "Event Management",
        "description": "Complete event management and coordination.",
        "unit": ServiceUnit.EVENT,
        "base_price": Decimal("25000.00"),
        "weekend_price": Decimal("28000.00"),
        "sac_code": "998596",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "DECORATION_SERVICES",
        "code": "DEC001",
        "name": "Decoration Services",
        "description": "Floral, stage, and thematic event decoration.",
        "unit": ServiceUnit.FIXED,
        "base_price": Decimal("18000.00"),
        "weekend_price": Decimal("20000.00"),
        "sac_code": "998599",
        "default_gst_rate": Decimal("18.00"),
    },
    {
        "category_code": "OTHER_ACTIVITIES",
        "code": "ACT001",
        "name": "Other Activities",
        "description": "Agro tourism activities, games, tractor ride, and bonfire.",
        "unit": ServiceUnit.UNIT,
        "base_price": Decimal("1200.00"),
        "weekend_price": Decimal("1500.00"),
        "sac_code": "999699",
        "default_gst_rate": Decimal("18.00"),
    },
]


class Command(BaseCommand):
    help = "Seed realistic Services and physical Resources for Eknath Agro Tourism."

    def handle(self, *args, **options):
        svc_created = 0
        for row in [*SERVICES_DATA, *STANDARD_SERVICES_DATA]:
            cat = ServiceCategory.objects.filter(code=row["category_code"]).first()
            if not cat:
                continue
            _, created = Service.objects.get_or_create(
                code=row["code"],
                defaults={
                    "category": cat,
                    "name": row["name"],
                    "description": row["description"],
                    "unit": row["unit"],
                    "base_price": row["base_price"],
                    "weekend_price": row["weekend_price"],
                    "sac_code": row["sac_code"],
                    "default_gst_rate": row["default_gst_rate"],
                    "is_active": True,
                },
            )
            if created:
                svc_created += 1

        res_created = 0
        for r in RESOURCES_DATA:
            svc = Service.objects.filter(code=r["svc"]).first()
            _, created = Resource.objects.get_or_create(
                code=r["code"],
                defaults={
                    "resource_type": r["type"],
                    "name": r["name"],
                    "service": svc,
                    "capacity": r["cap"],
                    "base_rate": r["rate"],
                    "occupancy_status": OccupancyStatus.AVAILABLE,
                    "is_active": True,
                },
            )
            if created:
                res_created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Catalog seeded: {svc_created} new service(s), {res_created} new resource(s)."
            )
        )
