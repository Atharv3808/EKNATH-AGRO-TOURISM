from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from apps.vendors.models import Vendor

User = get_user_model()


@pytest.mark.django_db
def test_expenses_itc_tracking_vendor_payments_and_rbac():
    acc_role, _ = Role.objects.get_or_create(code=RoleCode.ACCOUNTANT, defaults={"name": "Accountant"})
    admin_role, _ = Role.objects.get_or_create(code=RoleCode.ADMIN, defaults={"name": "Admin"})
    acc = User.objects.create_user(email="eacc@eknath.in", username="eacc@eknath.in", password="Password123!", role=acc_role)
    admin = User.objects.create_user(email="eadmin@eknath.in", username="eadmin@eknath.in", password="Password123!", role=admin_role)

    vendor = Vendor.objects.create(name="Satara Fresh Foods", mobile="9822334455", category="Groceries")

    client = APIClient()
    client.force_authenticate(user=acc)

    # Create non-ITC expense and ITC-eligible expense
    e1 = client.post(
        reverse("expense-list"),
        {
            "category": "FOOD_GROCERIES",
            "vendor": vendor.id,
            "description": "Vegetables & Dairy",
            "amount": "5000.00",
            "gst_amount": "250.00",
            "is_itc_eligible": False,
            "payment_method": "CREDIT",
        },
        format="json",
    )
    e2 = client.post(
        reverse("expense-list"),
        {
            "category": "MAINTENANCE",
            "description": "Electrical supplies",
            "amount": "2000.00",
            "gst_amount": "360.00",
            "is_itc_eligible": True,
            "payment_method": "UPI",
        },
        format="json",
    )
    assert e1.status_code == status.HTTP_201_CREATED
    assert e2.status_code == status.HTTP_201_CREATED

    # Summary tracks eligible ITC separately
    sum_res = client.get(reverse("expense-summary"))
    assert sum_res.status_code == status.HTTP_200_OK
    assert Decimal(sum_res.data["total_gst_amount"]) == Decimal("610.00")
    assert Decimal(sum_res.data["eligible_itc_amount"]) == Decimal("360.00")

    # Upload attachment
    pdf_file = SimpleUploadedFile("bill.pdf", b"%PDF-1.4 sample", content_type="application/pdf")
    att_res = client.post(
        reverse("expense-upload-attachment", args=[e1.data["id"]]),
        {"file": pdf_file},
        format="multipart",
    )
    assert att_res.status_code == status.HTTP_201_CREATED

    # Vendor payment & vendor ledger
    vp_res = client.post(
        reverse("vendor-payment-list"),
        {
            "vendor": vendor.id,
            "expense": e1.data["id"],
            "amount": "3000.00",
            "payment_method": "BANK_TRANSFER",
        },
        format="json",
    )
    assert vp_res.status_code == status.HTTP_201_CREATED

    v_ledger = client.get(reverse("vendor-ledger", args=[vendor.id]))
    assert v_ledger.status_code == status.HTTP_200_OK
    assert Decimal(v_ledger.data["total_billed"]) == Decimal("5250.00")
    assert Decimal(v_ledger.data["outstanding_payable"]) == Decimal("2250.00")

    # Accountant cannot delete expense (403); Admin can soft-delete
    assert client.delete(reverse("expense-detail", args=[e2.data["id"]])).status_code == status.HTTP_403_FORBIDDEN
    client.force_authenticate(user=admin)
    assert client.delete(reverse("expense-detail", args=[e2.data["id"]])).status_code == status.HTTP_204_NO_CONTENT
