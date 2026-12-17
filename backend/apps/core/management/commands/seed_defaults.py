from datetime import date
from django.core.management.base import BaseCommand
from django.db import transaction

# pyrefly: ignore[missing-import]
from apps.accounts.models import Role, RoleCode
# pyrefly: ignore[missing-import]
from apps.core.models import BusinessProfile, BusinessSettings, FinancialYear


class Command(BaseCommand):
    help = "Seed initial Roles, Eknath Agro Tourism BusinessProfile/Settings, and active FinancialYear."

    @transaction.atomic
    def handle(self, *args, **options):
        for code, name in RoleCode.choices:
            Role.objects.get_or_create(code=code, defaults={"name": name})

        profile, _ = BusinessProfile.objects.get_or_create(
            gstin="27ADGFS3125H1Z4",
            defaults={
                "business_name": "Eknath Agro Tourism",
                "legal_entity_name": "Shelke Udyog Samuh",
                "address": "Lonand, Khandala Naka, Tal. Khandala, Dist. Satara – 415521, Maharashtra",
                "city": "Lonand",
                "state": "Maharashtra",
                "state_code": "27",
                "pin_code": "415521",
                "contact_number": "8689800199",
                "is_active": True,
            },
        )
        BusinessSettings.objects.get_or_create(business_profile=profile)

        fy, created = FinancialYear.objects.get_or_create(
            code="2026-27",
            defaults={
                "start_date": date(2026, 4, 1),
                "end_date": date(2027, 3, 31),
                "is_active": not FinancialYear.objects.filter(is_active=True).exists(),
            },
        )
        self.stdout.write(self.style.SUCCESS(f"Seeded defaults successfully (FY={fy.code})."))
