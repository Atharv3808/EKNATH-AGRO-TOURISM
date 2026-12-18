"""Validation shared by invoice entry and booking conversion."""
from rest_framework.exceptions import ValidationError

from apps.accounts.models import RoleCode
from .models import SupplyClassification


def needs_confirmation(rule):
    return bool(rule and (
        rule.configuration.requires_supply_confirmation
        or rule.configuration.supply_classification in (SupplyClassification.COMPOSITE, SupplyClassification.MIXED)
    ))


def validate_billing_rule(rule, *, category_id, actor, reason="", override=False):
    if override:
        return  # The caller separately enforces the authorized tax override and its reason.
    if not rule:
        raise ValidationError({"items": "No approved GST rule applies to this line. Select a configured service or use an authorized tax override with a reason."})
    if needs_confirmation(rule):
        if not actor or not actor.has_role(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.MANAGER):
            raise ValidationError({"items": "A manager must confirm the supply classification for this package."})
        if not isinstance(reason, str) or len(reason.strip()) < 3 or len(reason.strip()) > 255:
            raise ValidationError({"items": "Enter the reviewed supply classification and reason for this package."})
