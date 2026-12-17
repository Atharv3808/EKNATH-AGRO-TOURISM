import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode

User = get_user_model()


@pytest.mark.django_db
def test_vendor_crud_and_rbac():
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    acc_role, _ = Role.objects.get_or_create(code=RoleCode.ACCOUNTANT, defaults={"name": "Accountant"})

    staff = User.objects.create_user(email="vstaff@eknath.in", username="vstaff@eknath.in", password="Password123!", role=staff_role)
    accountant = User.objects.create_user(email="vacc@eknath.in", username="vacc@eknath.in", password="Password123!", role=acc_role)

    client = APIClient()
    client.force_authenticate(user=staff)
    assert client.get(reverse("vendor-list")).status_code == status.HTTP_403_FORBIDDEN

    client.force_authenticate(user=accountant)
    res = client.post(
        reverse("vendor-list"),
        {
            "name": "Khandala Dairy Suppliers",
            "contact_person": "Ramesh Patil",
            "mobile": "9822001122",
            "state": "Maharashtra",
            "state_code": "27",
            "gstin": "27AABCU9603R1ZM",
            "category": "Groceries",
        },
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.data["name"] == "Khandala Dairy Suppliers"
