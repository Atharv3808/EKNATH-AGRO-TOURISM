import re
from django.core.exceptions import ValidationError

GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")
MOBILE_REGEX = re.compile(r"^[6-9][0-9]{9}$")
PIN_CODE_REGEX = re.compile(r"^[1-9][0-9]{5}$")
STATE_CODE_REGEX = re.compile(r"^[0-9]{2}$")


def validate_gstin(value: str) -> None:
    if not value:
        return
    normalized = value.strip().upper()
    if not GSTIN_REGEX.match(normalized):
        raise ValidationError(
            "Invalid GSTIN format. Expected 15-character GSTIN (e.g., 27ADGFS3125H1Z4)."
        )


def validate_indian_mobile(value: str) -> None:
    if not value:
        return
    normalized = value.strip()
    if not MOBILE_REGEX.match(normalized):
        raise ValidationError("Invalid Indian mobile number. Expected 10 digits starting with 6-9.")


def validate_pin_code(value: str) -> None:
    if not value:
        return
    normalized = value.strip()
    if not PIN_CODE_REGEX.match(normalized):
        raise ValidationError("Invalid PIN code. Expected 6 digits.")


def validate_gstin_state_consistency(gstin: str, state_code: str) -> None:
    if gstin and state_code:
        if gstin.strip().upper()[:2] != state_code.strip():
            raise ValidationError(
                f"GSTIN state prefix ({gstin[:2]}) does not match state code ({state_code})."
            )
