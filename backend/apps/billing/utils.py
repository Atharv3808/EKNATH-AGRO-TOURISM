from decimal import Decimal, ROUND_HALF_UP

_ONES = (
    "",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
)
_TENS = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")


def _two_digits(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return f"{_TENS[n // 10]} {_ONES[n % 10]}".strip()


def _three_digits(n: int) -> str:
    if n == 0:
        return ""
    if n < 100:
        return _two_digits(n)
    rem = n % 100
    prefix = f"{_ONES[n // 100]} Hundred"
    return f"{prefix} {_two_digits(rem)}".strip() if rem else prefix


def integer_to_indian_words(n: int) -> str:
    if n == 0:
        return "Zero"
    parts = []
    crores, n = divmod(n, 10_000_000)
    lakhs, n = divmod(n, 100_000)
    thousands, rem = divmod(n, 1_000)
    if crores:
        parts.append(f"{integer_to_indian_words(crores)} Crore")
    if lakhs:
        parts.append(f"{_two_digits(lakhs)} Lakh")
    if thousands:
        parts.append(f"{_two_digits(thousands)} Thousand")
    if rem:
        parts.append(_three_digits(rem))
    return " ".join(parts).strip()


def amount_to_indian_words(amount: Decimal) -> str:
    """Convert a Decimal INR amount into Indian currency words (Crore/Lakh/Paise)."""
    quantized = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if quantized < 0:
        return f"Minus {amount_to_indian_words(abs(quantized))}"

    rupees = int(quantized)
    paise = int((quantized - Decimal(rupees)) * 100)

    rupee_words = f"Rupees {integer_to_indian_words(rupees)}"
    if paise:
        paise_words = f"and {_two_digits(paise)} Paise"
        return f"{rupee_words} {paise_words} Only"
    return f"{rupee_words} Only"
