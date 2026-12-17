import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.fixture
def staff_user(db):
    role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    return User.objects.create_user(
        email="custstaff@eknathagro.in",
        username="custstaff@eknathagro.in",
        password="Password123!",
        role=role,
    )


@pytest.mark.django_db
def test_customer_crud_validation_and_soft_delete(staff_user):
    client = APIClient()

    # Unauthenticated blocked
    assert client.get(reverse("customer-list")).status_code == status.HTTP_401_UNAUTHORIZED

    client.force_authenticate(user=staff_user)

    # Invalid GSTIN state mismatch
    bad_res = client.post(
        reverse("customer-list"),
        {
            "name": "Pune Events Pvt Ltd",
            "mobile": "9876543210",
            "state": "Maharashtra",
            "state_code": "27",
            "gstin": "29ABCDE1234F1Z5",
            "customer_type": "BUSINESS",
        },
        format="json",
    )
    assert bad_res.status_code == status.HTTP_400_BAD_REQUEST

    # Valid customer creation
    create_res = client.post(
        reverse("customer-list"),
        {
            "name": "Satara Agro Co",
            "mobile": "9876543210",
            "email": "contact@sataraagro.in",
            "city": "Satara",
            "state": "Maharashtra",
            "state_code": "27",
            "pin_code": "415521",
            "gstin": "27ABCDE1234F1Z5",
            "customer_type": "BUSINESS",
        },
        format="json",
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    cust_id = create_res.data["id"]

    # Search by mobile
    search_res = client.get(reverse("customer-list"), {"search": "9876543210"})
    assert search_res.status_code == status.HTTP_200_OK
    assert search_res.data["count"] == 1

    # Soft delete
    del_res = client.delete(reverse("customer-detail", args=[cust_id]))
    assert del_res.status_code == status.HTTP_204_NO_CONTENT
    assert client.get(reverse("customer-list")).data["count"] == 0
