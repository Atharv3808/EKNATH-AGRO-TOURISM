from unittest.mock import MagicMock, patch

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.core.tasks import health_ping
from config.celery import app as celery_app


@pytest.mark.django_db
def test_health_check_healthy():
    client = APIClient()
    mock_redis = MagicMock()
    mock_redis.ping.return_value = True

    with patch("apps.core.views.redis.from_url", return_value=mock_redis):
        response = client.get(reverse("health-check"))

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "eknath-agro-tourism-api"
    assert data["checks"]["database"]["status"] == "ok"
    assert data["checks"]["redis"]["status"] == "ok"


@pytest.mark.django_db
def test_health_check_redis_down_returns_503():
    client = APIClient()
    with patch("apps.core.views.redis.from_url", side_effect=ConnectionError("Redis down")):
        response = client.get(reverse("health-check"))

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    data = response.json()
    assert data["status"] == "degraded"
    assert data["checks"]["database"]["status"] == "ok"
    assert data["checks"]["redis"]["status"] == "error"


def test_celery_app_and_tasks_registered():
    assert celery_app.main == "eknath_agro"
    result = health_ping()
    assert result["status"] == "ok"
    assert "timestamp" in result


@pytest.mark.django_db
def test_business_profile_financial_year_and_audit_logs():
    from django.contrib.auth import get_user_model
    from apps.accounts.models import Role, RoleCode
    from apps.core.models import AuditLog, FinancialYear

    User = get_user_model()
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    admin_role, _ = Role.objects.get_or_create(code=RoleCode.ADMIN, defaults={"name": "Administrator"})

    staff = User.objects.create_user(email="corestaff@eknath.in", username="corestaff@eknath.in", password="Password123!", role=staff_role)
    admin = User.objects.create_user(email="coreadmin@eknath.in", username="coreadmin@eknath.in", password="Password123!", role=admin_role)

    client = APIClient()

    # Admin creates BusinessProfile and FinancialYears
    client.force_authenticate(user=admin)
    bp_res = client.post(
        reverse("business-profile-list"),
        {
            "business_name": "Eknath Agro Tourism",
            "legal_entity_name": "Shelke Udyog Samuh",
            "gstin": "27ADGFS3125H1Z4",
            "address": "Lonand, Satara",
            "state": "Maharashtra",
            "state_code": "27",
            "pin_code": "415521",
            "contact_number": "8689800199",
        },
        format="json",
    )
    assert bp_res.status_code == status.HTTP_201_CREATED
    assert bp_res.data["settings"]["invoice_prefix"] == "EAT"

    # Invalid FY dates rejected (must be April 1 - March 31)
    bad_fy = client.post(
        reverse("financial-year-list"),
        {"code": "2026-BAD", "start_date": "2026-01-01", "end_date": "2026-12-31"},
        format="json",
    )
    assert bad_fy.status_code == status.HTTP_400_BAD_REQUEST

    fy1 = client.post(
        reverse("financial-year-list"),
        {"code": "2025-26", "start_date": "2025-04-01", "end_date": "2026-03-31"},
        format="json",
    )
    fy2 = client.post(
        reverse("financial-year-list"),
        {"code": "2026-27", "start_date": "2026-04-01", "end_date": "2027-03-31"},
        format="json",
    )
    assert fy1.status_code == status.HTTP_201_CREATED
    assert fy2.status_code == status.HTTP_201_CREATED

    # Activate FY1 then FY2 -> only FY2 remains active
    assert client.post(reverse("financial-year-activate", args=[fy1.data["id"]])).status_code == status.HTTP_200_OK
    assert client.post(reverse("financial-year-activate", args=[fy2.data["id"]])).status_code == status.HTTP_200_OK
    assert FinancialYear.objects.filter(is_active=True).count() == 1
    assert FinancialYear.objects.get(is_active=True).code == "2026-27"

    # Audit log readable by Admin, forbidden for Staff
    assert client.get(reverse("audit-log-list")).status_code == status.HTTP_200_OK
    assert AuditLog.objects.filter(model_name="FinancialYear", action="ACTIVATE").exists()

    client.force_authenticate(user=staff)
    assert client.get(reverse("audit-log-list")).status_code == status.HTTP_403_FORBIDDEN
    assert client.get(reverse("business-profile-list")).status_code == status.HTTP_200_OK
    assert client.post(reverse("business-profile-list"), {}, format="json").status_code == status.HTTP_403_FORBIDDEN
