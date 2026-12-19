import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode

User = get_user_model()


@pytest.fixture
def roles(db):
    created = {}
    for code, name in RoleCode.choices:
        created[code], _ = Role.objects.get_or_create(code=code, defaults={"name": name})
    return created


@pytest.fixture
def create_user(roles):
    def _make(email, role_code, password="Password123!"):
        return User.objects.create_user(
            email=email,
            username=email,
            password=password,
            role=roles[role_code],
            first_name=role_code.title(),
        )

    return _make


@pytest.mark.django_db
def test_jwt_login_refresh_me_and_logout(create_user):
    user = create_user("staff@eknathagro.in", RoleCode.STAFF)
    client = APIClient()

    # Login
    login_res = client.post(
        reverse("auth-login"),
        {"email": user.email, "password": "Password123!"},
        format="json",
    )
    assert login_res.status_code == status.HTTP_200_OK
    access = login_res.data["access"]
    refresh = login_res.data["refresh"]
    assert login_res.data["user"]["role_code"] == RoleCode.STAFF

    # Unauthenticated /me rejected
    assert client.get(reverse("auth-me")).status_code == status.HTTP_401_UNAUTHORIZED

    # Authenticated /me
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    me_res = client.get(reverse("auth-me"))
    assert me_res.status_code == status.HTTP_200_OK
    assert me_res.data["email"] == user.email

    # Refresh rotates and blacklists the old refresh token
    refresh_res = client.post(reverse("auth-refresh"), {"refresh": refresh}, format="json")
    assert refresh_res.status_code == status.HTTP_200_OK
    new_refresh = refresh_res.data["refresh"]
    assert client.post(reverse("auth-refresh"), {"refresh": refresh}, format="json").status_code == status.HTTP_401_UNAUTHORIZED

    # Logout blacklists refresh token
    logout_res = client.post(reverse("auth-logout"), {"refresh": new_refresh}, format="json")
    assert logout_res.status_code == status.HTTP_205_RESET_CONTENT

    # Reusing blacklisted refresh token fails
    reuse_res = client.post(reverse("auth-refresh"), {"refresh": new_refresh}, format="json")
    assert reuse_res.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_user_management_rbac(create_user, roles):
    staff = create_user("staff2@eknathagro.in", RoleCode.STAFF)
    admin = create_user("admin@eknathagro.in", RoleCode.ADMIN)
    super_admin = create_user("super@eknathagro.in", RoleCode.SUPER_ADMIN)

    client = APIClient()

    # Staff cannot list or create users
    client.force_authenticate(user=staff)
    assert client.get(reverse("user-list")).status_code == status.HTTP_403_FORBIDDEN

    # Admin can create a Staff user
    client.force_authenticate(user=admin)
    res = client.post(
        reverse("user-list"),
        {
            "email": "newstaff@eknathagro.in",
            "username": "newstaff@eknathagro.in",
            "password": "StrongPassword123!",
            "role": roles[RoleCode.STAFF].id,
        },
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED

    # Admin cannot assign SUPER_ADMIN role
    res_sa = client.post(
        reverse("user-list"),
        {
            "email": "badsuper@eknathagro.in",
            "username": "badsuper@eknathagro.in",
            "password": "StrongPassword123!",
            "role": roles[RoleCode.SUPER_ADMIN].id,
        },
        format="json",
    )
    assert res_sa.status_code == status.HTTP_400_BAD_REQUEST

    # SuperAdmin can assign SUPER_ADMIN role
    client.force_authenticate(user=super_admin)
    res_ok = client.post(
        reverse("user-list"),
        {
            "email": "goodsuper@eknathagro.in",
            "username": "goodsuper@eknathagro.in",
            "password": "StrongPassword123!",
            "role": roles[RoleCode.SUPER_ADMIN].id,
        },
        format="json",
    )
    assert res_ok.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
@pytest.mark.parametrize("path", [
    "dashboard/summary/", "customers/", "bookings/", "services/", "invoices/",
    "payments/", "expenses/", "vendors/", "reports/gst/", "business-profiles/",
    "gst/configurations/", "auth/me/",
])
def test_workspace_endpoints_require_authentication(path):
    response = APIClient().get("/api/v1/" + path)
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
