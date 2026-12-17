from datetime import timedelta
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from apps.catalog.models import OccupancyStatus, Resource, ResourceType, Service, ServiceCategory, ServiceUnit
from apps.core.models import AuditLog
from apps.customers.models import Customer

User = get_user_model()


@pytest.fixture
def booking_env(db):
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    mgr_role, _ = Role.objects.get_or_create(code=RoleCode.MANAGER, defaults={"name": "Manager"})

    staff = User.objects.create_user(
        email="bstaff@eknath.in", username="bstaff@eknath.in", password="Password123!", role=staff_role
    )
    manager = User.objects.create_user(
        email="bmgr@eknath.in", username="bmgr@eknath.in", password="Password123!", role=mgr_role
    )

    cat = ServiceCategory.objects.create(name="Accommodation", code="ACCOM", sort_order=1)
    svc = Service.objects.create(
        category=cat,
        name="Cottage Stay",
        code="COT-STD",
        unit=ServiceUnit.NIGHT,
        base_price=Decimal("4000.00"),
    )
    cottage1 = Resource.objects.create(
        resource_type=ResourceType.COTTAGE,
        name="Cottage 1",
        code="COT-01",
        service=svc,
        capacity=4,
        base_rate=Decimal("4000.00"),
    )
    cottage2 = Resource.objects.create(
        resource_type=ResourceType.COTTAGE,
        name="Cottage 2",
        code="COT-02",
        service=svc,
        capacity=4,
        base_rate=Decimal("4000.00"),
    )
    hall = Resource.objects.create(
        resource_type=ResourceType.HALL,
        name="Main Hall",
        code="HALL-01",
        capacity=100,
        base_rate=Decimal("15000.00"),
    )
    customer = Customer.objects.create(
        name="Ajay Deshmukh",
        mobile="9876501234",
        city="Pune",
        state="Maharashtra",
        state_code="27",
    )
    return {
        "staff": staff,
        "manager": manager,
        "svc": svc,
        "cottage1": cottage1,
        "cottage2": cottage2,
        "hall": hall,
        "customer": customer,
    }


@pytest.mark.django_db
def test_booking_creation_overlap_prevention_and_multi_resource(booking_env):
    client = APIClient()
    client.force_authenticate(user=booking_env["staff"])

    now = timezone.now().replace(minute=0, second=0, microsecond=0)
    start1 = now + timedelta(days=2)
    end1 = start1 + timedelta(days=2)

    # Create booking with 2 resources + initial advance
    res = client.post(
        reverse("booking-list"),
        {
            "customer": booking_env["customer"].id,
            "booking_kind": "OVERNIGHT",
            "booking_scope": "GROUP",
            "status": "CONFIRMED",
            "start_datetime": start1.isoformat(),
            "end_datetime": end1.isoformat(),
            "guest_count": 6,
            "items": [
                {
                    "service": booking_env["svc"].id,
                    "resource": booking_env["cottage1"].id,
                    "description": "Cottage 1 - 2 nights",
                    "quantity": "2.00",
                    "unit_price": "4000.00",
                },
                {
                    "resource": booking_env["hall"].id,
                    "description": "Main Hall",
                    "quantity": "1.00",
                    "unit_price": "15000.00",
                },
            ],
            "initial_advance": {
                "amount": "5000.00",
                "payment_method": "UPI",
                "transaction_reference": "UPI-ADV-1001",
            },
        },
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.data["booking_reference"].startswith("BKG-")
    assert Decimal(res.data["estimated_value"]) == Decimal("23000.00")
    assert Decimal(res.data["advance_received"]) == Decimal("5000.00")
    assert Decimal(res.data["outstanding_amount"]) == Decimal("18000.00")

    # Overlapping booking on cottage1 must be rejected
    overlap_res = client.post(
        reverse("booking-list"),
        {
            "new_customer": {"name": "Sneha Joshi", "mobile": "9811223344"},
            "booking_kind": "OVERNIGHT",
            "status": "CONFIRMED",
            "start_datetime": (start1 + timedelta(hours=6)).isoformat(),
            "end_datetime": (end1 + timedelta(days=1)).isoformat(),
            "guest_count": 2,
            "items": [
                {
                    "resource": booking_env["cottage1"].id,
                    "description": "Cottage 1",
                    "quantity": "1.00",
                    "unit_price": "4000.00",
                }
            ],
        },
        format="json",
    )
    assert overlap_res.status_code == status.HTTP_400_BAD_REQUEST

    # Availability endpoint shows cottage1 unavailable, cottage2 available
    avail_res = client.get(
        reverse("resource-availability"),
        {"start_datetime": start1.isoformat(), "end_datetime": end1.isoformat()},
    )
    assert avail_res.status_code == status.HTTP_200_OK
    by_code = {r["code"]: r for r in avail_res.data["resources"]}
    assert by_code["COT-01"]["is_available"] is False
    assert by_code["COT-02"]["is_available"] is True


@pytest.mark.django_db
def test_booking_checkin_checkout_transitions_and_occupancy(booking_env):
    client = APIClient()
    client.force_authenticate(user=booking_env["staff"])

    start = timezone.now() + timedelta(hours=1)
    end = start + timedelta(days=1)

    create_res = client.post(
        reverse("booking-list"),
        {
            "customer": booking_env["customer"].id,
            "status": "ENQUIRY",
            "start_datetime": start.isoformat(),
            "end_datetime": end.isoformat(),
            "guest_count": 2,
            "items": [
                {
                    "resource": booking_env["cottage2"].id,
                    "description": "Cottage 2",
                    "quantity": "1.00",
                    "unit_price": "4000.00",
                }
            ],
        },
        format="json",
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    bkg_id = create_res.data["id"]

    # Cannot check in an ENQUIRY booking
    bad_checkin = client.post(reverse("booking-check-in", args=[bkg_id]), {}, format="json")
    assert bad_checkin.status_code == status.HTTP_400_BAD_REQUEST

    # Confirm -> Check-in -> Check-out
    assert client.post(reverse("booking-confirm", args=[bkg_id])).status_code == status.HTTP_200_OK

    ci_res = client.post(
        reverse("booking-check-in", args=[bkg_id]),
        {"confirmed_guest_count": 3, "check_in_notes": "ID verified"},
        format="json",
    )
    assert ci_res.status_code == status.HTTP_200_OK
    assert ci_res.data["status"] == "CHECKED_IN"
    booking_env["cottage2"].refresh_from_db()
    assert booking_env["cottage2"].occupancy_status == OccupancyStatus.OCCUPIED

    co_res = client.post(
        reverse("booking-check-out", args=[bkg_id]),
        {"check_out_notes": "Keys returned"},
        format="json",
    )
    assert co_res.status_code == status.HTTP_200_OK
    assert co_res.data["status"] == "CHECKED_OUT"
    booking_env["cottage2"].refresh_from_db()
    assert booking_env["cottage2"].occupancy_status == OccupancyStatus.AVAILABLE

    # Cannot edit or cancel after CHECKED_OUT
    assert (
        client.patch(reverse("booking-detail", args=[bkg_id]), {"guest_count": 4}, format="json").status_code
        == status.HTTP_400_BAD_REQUEST
    )
    assert (
        client.post(
            reverse("booking-cancel", args=[bkg_id]),
            {"cancellation_reason": "Too late"},
            format="json",
        ).status_code
        == status.HTTP_400_BAD_REQUEST
    )


@pytest.mark.django_db
def test_booking_ledger_payments_refunds_and_rbac(booking_env):
    client = APIClient()
    staff = booking_env["staff"]
    manager = booking_env["manager"]

    start = timezone.now() + timedelta(days=5)
    end = start + timedelta(days=1)

    client.force_authenticate(user=staff)
    res = client.post(
        reverse("booking-list"),
        {
            "customer": booking_env["customer"].id,
            "status": "CONFIRMED",
            "start_datetime": start.isoformat(),
            "end_datetime": end.isoformat(),
            "guest_count": 2,
            "items": [
                {
                    "resource": booking_env["cottage1"].id,
                    "description": "Cottage 1",
                    "quantity": "1.00",
                    "unit_price": "4000.00",
                }
            ],
        },
        format="json",
    )
    bkg_id = res.data["id"]

    # Record partial payment
    p1 = client.post(
        reverse("booking-record-payment", args=[bkg_id]),
        {
            "entry_type": "PARTIAL_PAYMENT",
            "payment_method": "UPI",
            "amount": "2500.00",
            "transaction_reference": "TXN-999",
        },
        format="json",
    )
    assert p1.status_code == status.HTTP_201_CREATED

    # Duplicate transaction reference rejected
    p_dup = client.post(
        reverse("booking-record-payment", args=[bkg_id]),
        {
            "entry_type": "FINAL_PAYMENT",
            "payment_method": "UPI",
            "amount": "1500.00",
            "transaction_reference": "TXN-999",
        },
        format="json",
    )
    assert p_dup.status_code == status.HTTP_400_BAD_REQUEST

    # Staff cannot record REFUND (403)
    refund_staff = client.post(
        reverse("booking-record-payment", args=[bkg_id]),
        {"entry_type": "REFUND", "payment_method": "CASH", "amount": "500.00"},
        format="json",
    )
    assert refund_staff.status_code == status.HTTP_403_FORBIDDEN

    # Staff cannot delete booking (403) or toggle maintenance (403)
    assert client.delete(reverse("booking-detail", args=[bkg_id])).status_code == status.HTTP_403_FORBIDDEN
    assert (
        client.post(
            reverse("resource-maintenance", args=[booking_env["cottage2"].id]),
            {"occupancy_status": "MAINTENANCE"},
            format="json",
        ).status_code
        == status.HTTP_403_FORBIDDEN
    )

    # Manager can record refund and check ledger
    client.force_authenticate(user=manager)
    refund_mgr = client.post(
        reverse("booking-record-payment", args=[bkg_id]),
        {"entry_type": "REFUND", "payment_method": "CASH", "amount": "500.00"},
        format="json",
    )
    assert refund_mgr.status_code == status.HTTP_201_CREATED

    ledger_res = client.get(reverse("booking-ledger", args=[bkg_id]))
    assert ledger_res.status_code == status.HTTP_200_OK
    assert Decimal(ledger_res.data["total_collected"]) == Decimal("2000.00")
    assert Decimal(ledger_res.data["outstanding_amount"]) == Decimal("2000.00")

    # Manager cannot delete CONFIRMED booking (must cancel first)
    assert client.delete(reverse("booking-detail", args=[bkg_id])).status_code == status.HTTP_400_BAD_REQUEST

    # Cancel booking -> cannot check in after cancel
    cancel_res = client.post(
        reverse("booking-cancel", args=[bkg_id]),
        {"cancellation_reason": "Guest postponed"},
        format="json",
    )
    assert cancel_res.status_code == status.HTTP_200_OK
    assert (
        client.post(reverse("booking-check-in", args=[bkg_id]), {}, format="json").status_code
        == status.HTTP_400_BAD_REQUEST
    )

    # Dashboard, calendar, search, history & audit logs
    assert client.get(reverse("booking-dashboard")).status_code == status.HTTP_200_OK
    assert client.get(reverse("booking-calendar"), {"view": "monthly"}).status_code == status.HTTP_200_OK
    assert client.get(reverse("booking-history", args=[bkg_id])).status_code == status.HTTP_200_OK
    assert client.get(reverse("booking-list"), {"search": "Ajay"}).data["count"] == 1
    assert AuditLog.objects.filter(model_name="Booking", object_id=str(bkg_id)).exists()
