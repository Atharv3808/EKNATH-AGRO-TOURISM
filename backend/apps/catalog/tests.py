from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode

User = get_user_model()


@pytest.mark.django_db
def test_catalog_services_and_resources_rbac():
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    mgr_role, _ = Role.objects.get_or_create(code=RoleCode.MANAGER, defaults={"name": "Manager"})

    staff = User.objects.create_user(email="cstaff@eknath.in", username="cstaff@eknath.in", password="Password123!", role=staff_role)
    manager = User.objects.create_user(email="cmgr@eknath.in", username="cmgr@eknath.in", password="Password123!", role=mgr_role)

    client = APIClient()

    # Manager creates category, service, and cottage resource
    client.force_authenticate(user=manager)
    cat_res = client.post(
        reverse("service-category-list"),
        {"name": "Accommodation", "code": "ACCOMMODATION", "sort_order": 1},
        format="json",
    )
    assert cat_res.status_code == status.HTTP_201_CREATED
    cat_id = cat_res.data["id"]

    svc_res = client.post(
        reverse("service-list"),
        {
            "category": cat_id,
            "name": "Deluxe Agro Cottage",
            "code": "COT-DLX",
            "unit": "NIGHT",
            "base_price": "4500.00",
            "weekend_price": "5500.00",
            "sac_code": "996311",
            "default_gst_rate": "5.00",
            "itc_eligible": False,
        },
        format="json",
    )
    assert svc_res.status_code == status.HTTP_201_CREATED
    assert Decimal(svc_res.data["base_price"]) == Decimal("4500.00")

    res_create = client.post(
        reverse("resource-list"),
        {
            "resource_type": "COTTAGE",
            "name": "Cottage 01 - Banyan",
            "code": "RES-COT-01",
            "service": svc_res.data["id"],
            "capacity": 4,
            "base_rate": "4500.00",
            "occupancy_status": "AVAILABLE",
        },
        format="json",
    )
    assert res_create.status_code == status.HTTP_201_CREATED

    # Staff can read resources/services, but cannot create/modify
    client.force_authenticate(user=staff)
    assert client.get(reverse("resource-list")).status_code == status.HTTP_200_OK
    assert client.post(
        reverse("resource-list"),
        {"resource_type": "TENT", "name": "Tent 1", "code": "T1", "capacity": 2, "base_rate": "2000.00"},
        format="json",
    ).status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_service_category_image_upload_replace_remove_and_rbac(settings, tmp_path):
    from io import BytesIO
    from PIL import Image
    from django.core.files.uploadedfile import SimpleUploadedFile
    from apps.catalog.models import ServiceCategory

    settings.MEDIA_ROOT = tmp_path

    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    mgr_role, _ = Role.objects.get_or_create(code=RoleCode.MANAGER, defaults={"name": "Manager"})
    staff = User.objects.create_user(email="imgstaff@eknath.in", username="imgstaff@eknath.in", password="Password123!", role=staff_role)
    manager = User.objects.create_user(email="imgmgr@eknath.in", username="imgmgr@eknath.in", password="Password123!", role=mgr_role)

    cat = ServiceCategory.objects.create(
        name="Cottage Accommodation",
        code="COT_PHOTO",
        description="Luxury agro cottages",
        starting_price=Decimal("4500.00"),
    )

    def make_png_bytes(width=1600, height=1000):
        buf = BytesIO()
        Image.new("RGB", (width, height), color=(27, 67, 50)).save(buf, format="PNG")
        return buf.getvalue()

    client = APIClient()

    # Staff cannot upload image (403)
    client.force_authenticate(user=staff)
    bad_role_res = client.post(
        reverse("service-category-manage-image", args=[cat.id]),
        {"image": SimpleUploadedFile("cottage.png", make_png_bytes(100, 100), content_type="image/png")},
        format="multipart",
    )
    assert bad_role_res.status_code == status.HTTP_403_FORBIDDEN

    # Manager uploads invalid non-image file -> 400
    client.force_authenticate(user=manager)
    invalid_res = client.post(
        reverse("service-category-manage-image", args=[cat.id]),
        {"image": SimpleUploadedFile("fake.txt", b"not an image", content_type="text/plain")},
        format="multipart",
    )
    assert invalid_res.status_code == status.HTTP_400_BAD_REQUEST

    # Manager uploads valid 1600x1000 PNG -> optimized <= 1200px & image_url returned
    up_res = client.post(
        reverse("service-category-manage-image", args=[cat.id]),
        {
            "image": SimpleUploadedFile("cottage.png", make_png_bytes(1600, 1000), content_type="image/png"),
            "image_alt_text": "Cottage exterior",
        },
        format="multipart",
    )
    assert up_res.status_code == status.HTTP_200_OK
    assert up_res.data["image_url"] is not None
    assert up_res.data["image_alt_text"] == "Cottage exterior"

    cat.refresh_from_db()
    with Image.open(cat.image.path) as saved_img:
        assert saved_img.width <= 1200

    # Remove image
    del_res = client.delete(reverse("service-category-manage-image", args=[cat.id]))
    assert del_res.status_code == status.HTTP_200_OK
    assert del_res.data["image_url"] is None
