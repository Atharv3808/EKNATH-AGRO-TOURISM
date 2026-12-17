from pathlib import Path
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand

from apps.catalog.image_utils import optimize_category_image
from apps.catalog.models import ServiceCategory, ServiceCategoryImage

# Verified visual mapping from /photos/
PHOTO_MAPPINGS = [
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.57 (1).jpeg",
        "category_code": "COTTAGE_UPTO_7500",
        "subject": "Twin brick-finish resort cottages with tiled roofs and green lawn",
        "is_primary": True,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.55.jpeg",
        "category_code": "COTTAGE_ABOVE_7500",
        "subject": "Luxury AC cottage bedroom interior with king bed and wooden ceiling",
        "is_primary": True,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.57.jpeg",
        "category_code": "COTTAGE_UPTO_7500",
        "subject": "Cottage veranda overlooking lush green lawn",
        "is_primary": False,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.59 (1).jpeg",
        "category_code": "COTTAGE_UPTO_7500",
        "subject": "Standalone cottage villa framed by coconut palm trees",
        "is_primary": False,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.56 (1).jpeg",
        "category_code": "OUTDOOR_CATERING",
        "subject": "Covered banquet dining pavilion with round tables and catering counter",
        "is_primary": True,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.56.jpeg",
        "category_code": "HALL_BOOKING",
        "subject": "Indoor AC banquet hall with chandeliers and marble flooring",
        "is_primary": True,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.59.jpeg",
        "category_code": "LAWN_BOOKING",
        "subject": "Event lawn with raised brick-backdrop open stage",
        "is_primary": True,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.03.00.jpeg",
        "category_code": "LAWN_BOOKING",
        "subject": "Lush green resort lawn in front of cottages",
        "is_primary": False,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.03.00 (1).jpeg",
        "category_code": "EVENT_MANAGEMENT",
        "subject": "Eknath Farm events showcase (weddings, birthdays, corporate events)",
        "is_primary": True,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.58.jpeg",
        "category_code": "ENTERTAINMENT_ACTIVITIES",
        "subject": "Blue-tiled swimming pool with deck and safety railing",
        "is_primary": True,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.58 (1).jpeg",
        "category_code": "DAY_PICNIC",
        "subject": "Garden pathway with gazebo and picnic lawn",
        "is_primary": True,
    },
    {
        "filename": "WhatsApp Image 2026-12-17 at 13.02.58 (2).jpeg",
        "category_code": None,
        "subject": "Property driveway and exterior courtyard (unassigned)",
        "is_primary": False,
    },
]


class Command(BaseCommand):
    help = "Import and map verified photos from /photos/ to ServiceCategory & gallery."

    def handle(self, *args, **options):
        photos_dir = Path(settings.BASE_DIR).parent / "photos"
        if not photos_dir.exists():
            self.stderr.write(f"Photos directory not found: {photos_dir}")
            return

        created_count = 0
        for idx, entry in enumerate(PHOTO_MAPPINGS):
            src = photos_dir / entry["filename"]
            if not src.exists():
                self.stderr.write(f"Missing photo: {src}")
                continue

            if ServiceCategoryImage.objects.filter(source_filename=entry["filename"]).exists():
                continue

            category = (
                ServiceCategory.objects.filter(code=entry["category_code"]).first()
                if entry["category_code"]
                else None
            )

            raw_bytes = src.read_bytes()
            uploaded = SimpleUploadedFile(src.name, raw_bytes, content_type="image/jpeg")
            optimized = optimize_category_image(uploaded)

            gallery_item = ServiceCategoryImage(
                category=category,
                source_filename=entry["filename"],
                detected_subject=entry["subject"],
                alt_text=entry["subject"],
                is_primary=bool(entry["is_primary"] and category),
                sort_order=idx,
            )
            gallery_item.image.save(optimized.name, optimized, save=False)
            gallery_item.save()
            created_count += 1

            if category and entry["is_primary"] and not category.image:
                gallery_item.image.open("rb")
                cat_bytes = gallery_item.image.read()
                gallery_item.image.close()
                category.image.save(
                    optimized.name,
                    ContentFile(cat_bytes),
                    save=False,
                )
                category.image_alt_text = entry["subject"]
                category.save(update_fields=["image", "image_alt_text", "updated_at"])

        self.stdout.write(
            self.style.SUCCESS(f"Synced {created_count} photo(s) from {photos_dir}.")
        )
