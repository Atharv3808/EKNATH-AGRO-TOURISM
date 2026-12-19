from datetime import date
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

# pyrefly: ignore[missing-import]
from apps.accounts.models import Role, RoleCode
# pyrefly: ignore[missing-import]
from apps.core.models import BusinessProfile
# pyrefly: ignore[missing-import]
from apps.gst.engine import calculate_line_gst, find_applicable_approved_rule
# pyrefly: ignore[missing-import]
from apps.gst.models import GSTConfiguration, GSTRuleVersion, PlaceOfSupplyRule, RuleApprovalStatus, SupplyClassification

User = get_user_model()


@pytest.mark.django_db
def test_approved_rule_is_used_without_ca_metadata():
    role, _ = Role.objects.get_or_create(code=RoleCode.ADMIN, defaults={"name": "Admin"})
    admin = User.objects.create_user(email="legacy@eknath.in", username="legacy", password="Password123!", role=role)
    cfg = GSTConfiguration.objects.create(code="LEGACY", name="Legacy", sac_code="996311")
    rule = GSTRuleVersion.objects.create(configuration=cfg, version_number=1, gst_rate=Decimal("5"),
        effective_from=date(2026, 4, 1), approval_status=RuleApprovalStatus.APPROVED, verified_by_ca=False)
    assert find_applicable_approved_rule(configuration=cfg, as_of_date=date(2026, 12, 18)) is not None
    client = APIClient()
    client.force_authenticate(user=admin)
    url = reverse("gst-rule-version-approve", args=[rule.id])
    assert client.post(url, {}, format="json").status_code == 200
    assert client.post(url, {"verified_by_ca": False, "legal_reference": "Reviewed reference"}, format="json").status_code == 200
    rule.refresh_from_db()
    assert not rule.verified_by_ca
    assert client.post(url, {"verified_by_ca": True, "legal_reference": "Reviewed reference"}, format="json").status_code == 200
    assert find_applicable_approved_rule(configuration=cfg, as_of_date=date(2026, 12, 18)) is not None


@pytest.mark.django_db
def test_gst_calculation_variants_and_place_of_supply():
    # Intra-state 5% inclusive (CGST 2.5% + SGST 2.5%) on 8000 - 500 = 7500
    intra = calculate_line_gst(
        quantity=Decimal("2"),
        unit_price=Decimal("4000.00"),
        discount_amount=Decimal("500.00"),
        gst_rate=Decimal("5.00"),
        is_tax_inclusive=True,
        business_state_code="27",
        customer_state_code="27",
    )
    assert intra.supply_type == "INTRA_STATE"
    assert intra.taxable_value == Decimal("7142.86")
    assert intra.cgst_amount == Decimal("178.57")
    assert intra.sgst_amount == Decimal("178.57")
    assert intra.igst_amount == Decimal("0.00")
    assert intra.line_total == Decimal("7500.00")

    # Intra-state 5% exclusive (explicit opt-in)
    excl = calculate_line_gst(
        quantity=Decimal("2"),
        unit_price=Decimal("4000.00"),
        discount_amount=Decimal("500.00"),
        gst_rate=Decimal("5.00"),
        is_tax_inclusive=False,
        business_state_code="27",
        customer_state_code="27",
    )
    assert excl.taxable_value == Decimal("7500.00")
    assert excl.line_total == Decimal("7875.00")

    # Immovable property / accommodation in Maharashtra stays INTRA_STATE even for Karnataka customer
    accom_oos = calculate_line_gst(
        quantity=Decimal("1"),
        unit_price=Decimal("5000.00"),
        gst_rate=Decimal("5.00"),
        business_state_code="27",
        customer_state_code="29",
        customer_gstin="29ABCDE1234F1Z5",
        place_of_supply_rule=PlaceOfSupplyRule.IMMOVABLE_OR_PERFORMANCE,
    )
    assert accom_oos.supply_type == "INTRA_STATE"
    assert accom_oos.place_of_supply_state_code == "27"

    # Registered B2B event management to Karnataka uses RECIPIENT_LOCATION -> INTER_STATE IGST (inclusive)
    inter = calculate_line_gst(
        quantity=Decimal("1"),
        unit_price=Decimal("10000.00"),
        gst_rate=Decimal("18.00"),
        business_state_code="27",
        customer_state_code="29",
        customer_gstin="29ABCDE1234F1Z5",
        place_of_supply_rule=PlaceOfSupplyRule.RECIPIENT_LOCATION,
    )
    assert inter.supply_type == "INTER_STATE"
    assert inter.taxable_value == Decimal("8474.58")
    assert inter.igst_amount == Decimal("1525.42")
    assert inter.cgst_amount == Decimal("0.00")
    assert inter.line_total == Decimal("10000.00")

    # Tax-inclusive 18% on Rs 1180 -> taxable Rs 1000, IGST/CGST+SGST Rs 180
    incl = calculate_line_gst(
        quantity=Decimal("1"),
        unit_price=Decimal("1180.00"),
        gst_rate=Decimal("18.00"),
        is_tax_inclusive=True,
        business_state_code="27",
        customer_state_code="27",
    )
    assert incl.taxable_value == Decimal("1000.00")
    assert incl.cgst_amount == Decimal("90.00")
    assert incl.sgst_amount == Decimal("90.00")
    assert incl.line_total == Decimal("1180.00")

    # Exempt supply always 0%
    exempt = calculate_line_gst(
        quantity=Decimal("1"),
        unit_price=Decimal("2000.00"),
        gst_rate=Decimal("18.00"),
        supply_classification=SupplyClassification.EXEMPT,
    )
    assert exempt.gst_rate == Decimal("0.00")
    assert exempt.line_total == Decimal("2000.00")


@pytest.mark.django_db
def test_gst_rule_approval_workflow_and_thresholds():
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    admin_role, _ = Role.objects.get_or_create(code=RoleCode.ADMIN, defaults={"name": "Admin"})
    staff = User.objects.create_user(email="gstaff@eknath.in", username="gstaff@eknath.in", password="Password123!", role=staff_role)
    admin = User.objects.create_user(email="gadmin@eknath.in", username="gadmin@eknath.in", password="Password123!", role=admin_role)

    BusinessProfile.objects.create(business_name="Eknath Agro Tourism", state_code="27")
    cfg = GSTConfiguration.objects.create(code="ACCOM", name="Accommodation", sac_code="996311")

    client = APIClient()
    client.force_authenticate(user=admin)

    # Create draft rule for <= 7500 (5%)
    r1 = client.post(
        reverse("gst-rule-version-list"),
        {
            "configuration": cfg.id,
            "version_number": 1,
            "gst_rate": "5.00",
            "cgst_rate": "2.50",
            "sgst_rate": "2.50",
            "igst_rate": "5.00",
            "unit_rate_threshold_max": "7500.00",
            "itc_eligible": False,
            "effective_from": "2026-04-01",
        },
        format="json",
    )
    assert r1.status_code == status.HTTP_201_CREATED
    rule_id = r1.data["id"]

    # Draft rule must NOT be active in engine
    assert find_applicable_approved_rule(configuration=cfg, unit_price=Decimal("4500.00"), as_of_date=date(2026, 12, 17)) is None

    # Staff cannot approve
    client.force_authenticate(user=staff)
    assert client.post(reverse("gst-rule-version-approve", args=[rule_id]), {"verified_by_ca": True}, format="json").status_code == status.HTTP_403_FORBIDDEN

    # Admin submits and approves with verified_by_ca=True
    client.force_authenticate(user=admin)
    assert client.post(reverse("gst-rule-version-submit-for-approval", args=[rule_id])).status_code == status.HTTP_200_OK
    app_res = client.post(reverse("gst-rule-version-approve", args=[rule_id]), {"verified_by_ca": True, "legal_reference": "Test notification reference"}, format="json")
    assert app_res.status_code == status.HTTP_200_OK
    assert app_res.data["approval_status"] == RuleApprovalStatus.APPROVED

    # Now engine finds it for <= 7500, and not for 8500
    assert find_applicable_approved_rule(configuration=cfg, unit_price=Decimal("4500.00"), as_of_date=date(2026, 12, 17)) is not None
    assert find_applicable_approved_rule(configuration=cfg, unit_price=Decimal("8500.00"), as_of_date=date(2026, 12, 17)) is None

    # Preview endpoint works
    prev_res = client.post(
        reverse("gst-calculate-preview"),
        {"configuration": cfg.id, "quantity": "2.00", "unit_price": "4500.00"},
        format="json",
    )
    assert prev_res.status_code == status.HTTP_200_OK
    assert Decimal(prev_res.data["gst_rate"]) == Decimal("5.00")
    assert Decimal(prev_res.data["line_total"]) == Decimal("9000.00")


@pytest.mark.django_db
def test_gst_rule_auto_version_auto_split_and_delete_protection():
    admin_role, _ = Role.objects.get_or_create(code=RoleCode.ADMIN, defaults={"name": "Admin"})
    admin = User.objects.create_user(email="autov@eknath.in", username="autov@eknath.in", password="Password123!", role=admin_role)
    cfg = GSTConfiguration.objects.create(code="AUTOV", name="Auto Version Test", sac_code="996311")
    client = APIClient()
    client.force_authenticate(user=admin)

    # First rule omits version_number and cgst/sgst/igst
    r1 = client.post(reverse("gst-rule-version-list"), {
        "configuration": cfg.id, "gst_rate": "5.00", "effective_from": "2026-04-01",
    }, format="json")
    assert r1.status_code == status.HTTP_201_CREATED, r1.data
    assert r1.data["version_number"] == 1
    assert Decimal(r1.data["cgst_rate"]) == Decimal("2.50")
    assert Decimal(r1.data["sgst_rate"]) == Decimal("2.50")
    assert Decimal(r1.data["igst_rate"]) == Decimal("5.00")

    # Second rule auto-increments version_number
    r2 = client.post(reverse("gst-rule-version-list"), {
        "configuration": cfg.id, "gst_rate": "18.00", "effective_from": "2026-05-01",
    }, format="json")
    assert r2.status_code == status.HTTP_201_CREATED, r2.data
    assert r2.data["version_number"] == 2

    # Invalid threshold range rejected
    bad = client.post(reverse("gst-rule-version-list"), {
        "configuration": cfg.id, "gst_rate": "5.00", "effective_from": "2026-04-01",
        "unit_rate_threshold_min": "5000.00", "unit_rate_threshold_max": "2000.00",
    }, format="json")
    assert bad.status_code == status.HTTP_400_BAD_REQUEST

    # Approve r1 then verify DELETE is blocked
    assert client.post(reverse("gst-rule-version-approve", args=[r1.data["id"]]), {}, format="json").status_code == 200
    assert client.delete(reverse("gst-rule-version-detail", args=[r1.data["id"]])).status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_gst_preview_handles_nulls_and_override_permissions():
    staff_role, _ = Role.objects.get_or_create(code=RoleCode.STAFF, defaults={"name": "Staff"})
    mgr_role, _ = Role.objects.get_or_create(code=RoleCode.MANAGER, defaults={"name": "Manager"})
    staff = User.objects.create_user(email="pstaff@eknath.in", username="pstaff@eknath.in", password="Password123!", role=staff_role)
    mgr = User.objects.create_user(email="pmgr@eknath.in", username="pmgr@eknath.in", password="Password123!", role=mgr_role)
    cfg = GSTConfiguration.objects.create(code="PREVNULL", name="Prev Null", sac_code="996311")
    GSTRuleVersion.objects.create(
        configuration=cfg, version_number=1, gst_rate=Decimal("5.00"),
        cgst_rate=Decimal("2.50"), sgst_rate=Decimal("2.50"), igst_rate=Decimal("5.00"),
        effective_from=date(2026, 4, 1), approval_status=RuleApprovalStatus.APPROVED,
    )
    client = APIClient()
    client.force_authenticate(user=staff)

    # Null optional fields must not 400
    res = client.post(reverse("gst-calculate"), {
        "customer_gstin": None, "explicit_place_of_supply": None,
        "items": [{"configuration": cfg.id, "sac_code": None, "gst_rate": None, "unit_price": "1000.00"}],
    }, format="json")
    assert res.status_code == status.HTTP_200_OK, res.data
    assert Decimal(res.data["lines"][0]["gst_rate"]) == Decimal("5.00")

    # Staff cannot preview tax override on single preview endpoint either
    deny = client.post(reverse("gst-calculate-preview"), {
        "configuration": cfg.id, "unit_price": "1000.00", "is_tax_overridden": True, "gst_rate": "12.00",
    }, format="json")
    assert deny.status_code == status.HTTP_400_BAD_REQUEST

    # Manager override works cleanly
    client.force_authenticate(user=mgr)
    ok = client.post(reverse("gst-calculate-preview"), {
        "configuration": cfg.id, "unit_price": "1000.00", "is_tax_overridden": True, "gst_rate": "12.00",
    }, format="json")
    assert ok.status_code == status.HTTP_200_OK, ok.data
    assert Decimal(ok.data["gst_rate"]) == Decimal("12.00")
    assert Decimal(ok.data["taxable_value"]) == Decimal("892.86")
    assert Decimal(ok.data["cgst_amount"]) == Decimal("53.57")
    assert Decimal(ok.data["sgst_amount"]) == Decimal("53.57")
    assert Decimal(ok.data["line_total"]) == Decimal("1000.00")
