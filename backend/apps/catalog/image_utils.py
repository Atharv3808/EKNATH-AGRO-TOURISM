from io import BytesIO
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def validate_category_image(file_obj) -> None:
    if not file_obj:
        return
    if file_obj.size > MAX_IMAGE_BYTES:
        raise ValidationError("Image file size cannot exceed 5 MB.")
    ext = Path(file_obj.name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError("Unsupported image format. Allowed: JPEG, PNG, WebP.")
    try:
        pos = file_obj.tell()
        img = Image.open(file_obj)
        img.verify()
        if img.format not in ALLOWED_FORMATS:
            raise ValidationError("Invalid image content. Allowed: JPEG, PNG, WebP.")
        file_obj.seek(pos)
    except (UnidentifiedImageError, OSError):
        raise ValidationError("Uploaded file is not a valid image.")


def optimize_category_image(file_obj, max_width: int = 1200) -> ContentFile:
    """Resize large images to max_width and save optimized WebP/JPEG/PNG."""
    file_obj.seek(0)
    img = Image.open(file_obj)
    fmt = img.format or "JPEG"
    if img.width > max_width:
        ratio = max_width / float(img.width)
        new_height = int(img.height * ratio)
        img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

    out = BytesIO()
    if fmt == "PNG":
        img.save(out, format="PNG", optimize=True)
        ext = "png"
    elif fmt == "WEBP":
        img.save(out, format="WEBP", quality=85, method=6)
        ext = "webp"
    else:
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        img.save(out, format="JPEG", quality=85, optimize=True)
        ext = "jpg"

    stem = Path(file_obj.name).stem
    return ContentFile(out.getvalue(), name=f"{stem}.{ext}")
