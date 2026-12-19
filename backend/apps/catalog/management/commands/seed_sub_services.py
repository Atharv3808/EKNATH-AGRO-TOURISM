"""Non-destructive seeding of Marathi names and PDF sub-service quick-add chips."""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalog.models import Service, ServiceCategory, ServiceUnit
from apps.gst.engine import find_applicable_approved_rule

CATEGORY_NAMES_MR = {
    "COTTAGE_UPTO_7500": "कॉटज निवास (₹७,५०० पर्यंत)",
    "COTTAGE_ABOVE_7500": "कॉटज निवास (₹७,५०० पेक्षा जास्त)",
    "TENT_ACCOM": "टेंट निवास",
    "RESTAURANT_FOOD": "जेवण / रेस्टॉरंट",
    "OUTDOOR_CATERING": "आउटडोअर केटरिंग",
    "HALL_BOOKING": "हॉल बुकिंग",
    "LAWN_BOOKING": "लॉन बुकिंग",
    "HALL_CATERING_PKG": "हॉल + केटरिंग पॅकेज",
    "EVENT_MANAGEMENT": "इव्हेंट मॅनेजमेंट",
    "DECORATION_SERVICES": "सजावट / डेकोरेशन",
    "ENTERTAINMENT_ACTIVITIES": "मनोरंजन / खेळ",
    "DAY_PICNIC": "डे पिकनिक",
    "OTHER_ACTIVITIES": "इतर सेवा",
}

EXISTING_SERVICE_NAMES_MR = {
    "SVC_COTTAGE_STD": "AC डिलक्स कॉटज निवास",
    "SVC_COTTAGE_SUITE": "प्रीमियम फॅमिली व्हिला कॉटज",
    "SVC_TENT_CAMP": "गार्डन कॅम्पिंग टेंट निवास",
    "SVC_DAY_PICNIC": "पूर्ण दिवस अ‍ॅग्रो पिकनिक पॅकेज",
    "SVC_MAHARASHTRIAN_THALI": "पारंपरिक महाराष्ट्रीयन थाळी",
    "SVC_BUFFET_CATERING": "बुफे केटरिंग (प्रति व्यक्ती)",
    "SVC_BANQUET_HALL": "AC बँक्वेट हॉल भाडे",
    "SVC_EVENT_LAWN": "ओपन-एअर इव्हेंट लॉन व स्टेज",
    "SVC_EVENT_MGMT": "संपूर्ण इव्हेंट मॅनेजमेंट",
    "SVC_STAGE_DECOR": "फुले व लायटिंग स्टेज सजावट",
    "SVC_POOL_RAINDANCE": "स्विमिंग पूल व रेन डान्स",
    "SVC_BONFIRE_TRACTOR": "ट्रॅक्टर राईड व शेकोटी",
    "COT001": "कॉटज निवास",
    "TENT001": "टेंट निवास",
    "PIC001": "डे पिकनिक",
    "FOOD001": "जेवण व केटरिंग",
    "HALL001": "हॉल बुकिंग",
    "LAWN001": "लॉन बुकिंग",
    "EVT001": "इव्हेंट मॅनेजमेंट",
    "DEC001": "सजावट सेवा",
    "ACT001": "इतर उपक्रम",
}

# Sub-services extracted directly from uploaded PDF pages 3-4 & screenshot
SUB_SERVICES = [
    # Cottage / Tent add-ons
    ("SUB_EXTRA_BED", "Extra Bed", "एक्स्ट्रा बेड", "COTTAGE_UPTO_7500", ServiceUnit.UNIT, Decimal("500.00"), "bed", "COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,TENT_ACCOM"),
    ("SUB_EXTRA_MATTRESS", "Extra Mattress", "एक्स्ट्रा गादी", "COTTAGE_UPTO_7500", ServiceUnit.UNIT, Decimal("300.00"), "mattress", "COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,TENT_ACCOM"),
    ("SUB_AC_CHARGE", "AC Charge", "AC चार्ज", "OTHER_ACTIVITIES", ServiceUnit.DAY, Decimal("800.00"), "ac", "COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,HALL_BOOKING"),
    ("SUB_BONFIRE", "Bonfire / Campfire", "शेकोटी / कॅम्पफायर", "ENTERTAINMENT_ACTIVITIES", ServiceUnit.EVENT, Decimal("500.00"), "flame", "COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,TENT_ACCOM,DAY_PICNIC"),
    ("SUB_POOL_GAMES", "Pool / Games", "पूल / खेळ", "ENTERTAINMENT_ACTIVITIES", ServiceUnit.UNIT, Decimal("300.00"), "waves", "COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,TENT_ACCOM,DAY_PICNIC"),
    ("SUB_VEHICLE_PARKING", "Vehicle / Parking", "गाडी / पार्किंग", "OTHER_ACTIVITIES", ServiceUnit.UNIT, Decimal("200.00"), "car", "COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,DAY_PICNIC,HALL_BOOKING,LAWN_BOOKING"),
    ("SUB_LAUNDRY", "Laundry Service", "धुलाई सेवा", "OTHER_ACTIVITIES", ServiceUnit.UNIT, Decimal("150.00"), "shirt", "COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500"),
    # Food / Meals / Tea-Snacks items (5% GST)
    ("SUB_TEA", "Tea", "चहा", "RESTAURANT_FOOD", ServiceUnit.UNIT, Decimal("15.00"), "coffee", "RESTAURANT_FOOD,COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,TENT_ACCOM,DAY_PICNIC"),
    ("SUB_BREAKFAST", "Breakfast / Snacks", "नाश्ता", "RESTAURANT_FOOD", ServiceUnit.PLATE, Decimal("80.00"), "utensils", "RESTAURANT_FOOD,COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,TENT_ACCOM,DAY_PICNIC"),
    ("SUB_VEG_THALI", "Veg Thali", "जेवण थाळी", "RESTAURANT_FOOD", ServiceUnit.PLATE, Decimal("300.00"), "soup", "RESTAURANT_FOOD,COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,TENT_ACCOM,DAY_PICNIC"),
    ("SUB_NONVEG_THALI", "Non-Veg Thali", "नॉनव्हेज थाळी", "RESTAURANT_FOOD", ServiceUnit.PLATE, Decimal("350.00"), "drumstick", "RESTAURANT_FOOD,COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,TENT_ACCOM"),
    ("SUB_WATER_BOTTLE", "Water Bottle", "पाणी बाटली", "RESTAURANT_FOOD", ServiceUnit.UNIT, Decimal("20.00"), "droplet", "RESTAURANT_FOOD,COTTAGE_UPTO_7500,COTTAGE_ABOVE_7500,HALL_BOOKING"),
    ("SUB_SWEETS", "Sweets / Dessert", "गोड पदार्थ", "RESTAURANT_FOOD", ServiceUnit.PLATE, Decimal("60.00"), "cake", "RESTAURANT_FOOD,OUTDOOR_CATERING,HALL_CATERING_PKG"),
    ("SUB_BEVERAGES", "Cold Drinks / Beverages", "पेये", "RESTAURANT_FOOD", ServiceUnit.UNIT, Decimal("40.00"), "cup", "RESTAURANT_FOOD,DAY_PICNIC"),
    # Day picnic / Hall / Lawn / Event add-ons
    ("SUB_TRACTOR_RIDE", "Bullock Cart / Tractor Ride", "बैलगाडी / ट्रॅक्टर राईड", "ENTERTAINMENT_ACTIVITIES", ServiceUnit.UNIT, Decimal("200.00"), "tractor", "DAY_PICNIC,COTTAGE_UPTO_7500"),
    ("SUB_CHAIRS_TABLES", "Chairs & Tables", "खुर्च्या व टेबल", "HALL_BOOKING", ServiceUnit.UNIT, Decimal("50.00"), "armchair", "HALL_BOOKING,LAWN_BOOKING,EVENT_MANAGEMENT"),
    ("SUB_SOUND_PROJ", "Sound / Projector", "साऊंड / प्रोजेक्टर", "ENTERTAINMENT_ACTIVITIES", ServiceUnit.EVENT, Decimal("3000.00"), "speaker", "HALL_BOOKING,LAWN_BOOKING,EVENT_MANAGEMENT"),
    ("SUB_GENERATOR", "Power / Generator", "वीज / जनरेटर", "OTHER_ACTIVITIES", ServiceUnit.EVENT, Decimal("2500.00"), "zap", "HALL_BOOKING,LAWN_BOOKING,EVENT_MANAGEMENT"),
    ("SUB_DJ_PHOTO", "DJ & Photography", "DJ / फोटो", "EVENT_MANAGEMENT", ServiceUnit.EVENT, Decimal("8000.00"), "camera", "EVENT_MANAGEMENT,LAWN_BOOKING,HALL_BOOKING"),
    ("SUB_EVENT_STAFF", "Event Helper Staff", "मदतनीस स्टाफ", "EVENT_MANAGEMENT", ServiceUnit.UNIT, Decimal("1000.00"), "users", "EVENT_MANAGEMENT,HALL_BOOKING,LAWN_BOOKING"),
]


class Command(BaseCommand):
    help = "Non-destructively populate Marathi labels and sub-service quick-add chips."

    @transaction.atomic
    def handle(self, *args, **options):
        cat_updated = 0
        for code, mr in CATEGORY_NAMES_MR.items():
            updated = ServiceCategory.objects.filter(code=code, name_mr="").update(name_mr=mr)
            cat_updated += updated

        svc_updated = 0
        for code, mr in EXISTING_SERVICE_NAMES_MR.items():
            updated = Service.objects.filter(code=code, name_mr="").update(name_mr=mr)
            svc_updated += updated

        created = 0
        for code, name, name_mr, cat_code, unit, price, icon_key, parents in SUB_SERVICES:
            cat = ServiceCategory.objects.filter(code=cat_code).first()
            if not cat:
                continue
            rule = find_applicable_approved_rule(service_category_id=cat.id, unit_price=price)
            _, is_new = Service.objects.get_or_create(
                code=code,
                defaults={
                    "category": cat,
                    "name": name,
                    "name_mr": name_mr,
                    "description": f"{name} ({name_mr})",
                    "unit": unit,
                    "base_price": price,
                    "sac_code": rule.configuration.sac_code if rule else "",
                    "default_gst_rate": rule.gst_rate if rule else Decimal("0.00"),
                    "itc_eligible": rule.itc_eligible if rule else False,
                    "icon_key": icon_key,
                    "is_addon": True,
                    "parent_category_codes": parents,
                    "is_active": True,
                },
            )
            created += int(is_new)

        self.stdout.write(
            self.style.SUCCESS(
                f"Marathi labels updated: categories={cat_updated}, services={svc_updated}; sub-services created={created}."
            )
        )
