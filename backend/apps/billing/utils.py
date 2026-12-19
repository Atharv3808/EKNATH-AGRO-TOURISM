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


_MR_0_99 = (
    "शून्य", "एक", "दोन", "तीन", "चार", "पाच", "सहा", "सात", "आठ", "नऊ",
    "दहा", "अकरा", "बारा", "तेरा", "चौदा", "पंधरा", "सोळा", "सतरा", "अठरा", "एकोणीस",
    "वीस", "एकवीस", "बावीस", "तेवीस", "चोवीस", "पंचवीस", "सव्वीस", "सत्तावीस", "अठ्ठावीस", "एकोणतीस",
    "तीस", "एकतीस", "बत्तीस", "तेहतीस", "चौतीस", "पस्तीस", "छत्तीस", "सदतीस", "अडतीस", "एकोणचाळीस",
    "चाळीस", "एक्केचाळीस", "बेचाळीस", "त्रेचाळीस", "चव्वेचाळीस", "पंचेचाळीस", "सेहेचाळीस", "सत्तेचाळीस", "अठ्ठेचाळीस", "एकोणपन्नास",
    "पन्नास", "एक्कावन्न", "बावन्न", "त्रेपन्न", "चोपन्न", "पंचावन्न", "छप्पन्न", "सत्तावन्न", "अठ्ठावन्न", "एकोणसाठ",
    "साठ", "एकसष्ठ", "बासष्ठ", "त्रेसष्ठ", "चौसष्ठ", "पासष्ठ", "सहासष्ठ", "सदुसष्ठ", "अडुसष्ठ", "एकोणसत्तर",
    "सत्तर", "एक्काहत्तर", "बाहत्तर", "त्र्याहत्तर", "चौऱ्याहत्तर", "पंच्याहत्तर", "शहात्तर", "सत्याहत्तर", "अठ्ठ्याहत्तर", "एकोणऐंशी",
    "ऐंशी", "एक्क्याऐंशी", "ब्याऐंशी", "त्र्याऐंशी", "चौऱ्याऐंशी", "पंच्याऐंशी", "शहाऐंशी", "सत्याऐंशी", "अठ्ठ्याऐंशी", "एकोणनव्वद",
    "नव्वद", "एक्क्याण्णव", "ब्याण्णव", "त्र्याण्णव", "चौऱ्याण्णव", "पंच्याण्णव", "शहाण्णव", "सत्याण्णव", "अठ्ठ्याण्णव", "नव्याण्णव",
)

_MR_HUNDREDS = {
    1: "शंभर", 2: "दोनशे", 3: "तीनशे", 4: "चारशे", 5: "पाचशे",
    6: "सहाशे", 7: "सातशे", 8: "आठशे", 9: "नऊशे",
}


def integer_to_marathi_words(n: int) -> str:
    if n == 0:
        return _MR_0_99[0]
    parts: list[str] = []
    crores, n = divmod(n, 10_000_000)
    lakhs, n = divmod(n, 100_000)
    thousands, rem = divmod(n, 1_000)
    if crores:
        parts.append(f"{integer_to_marathi_words(crores)} कोटी")
    if lakhs:
        parts.append(f"{_MR_0_99[lakhs]} लाख")
    if thousands:
        parts.append(f"{_MR_0_99[thousands]} हजार")
    if rem:
        hundreds, tens_rem = divmod(rem, 100)
        if hundreds:
            parts.append(_MR_HUNDREDS[hundreds])
        if tens_rem:
            parts.append(_MR_0_99[tens_rem])
    return " ".join(parts).strip()


def amount_to_marathi_words(amount: Decimal) -> str:
    """Convert a Decimal INR amount into Marathi currency words (e.g., बारा हजार सहाशे रुपये फक्त)."""
    quantized = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if quantized < 0:
        return f"उणे {amount_to_marathi_words(abs(quantized))}"

    rupees = int(quantized)
    paise = int((quantized - Decimal(rupees)) * 100)
    rupee_words = f"{integer_to_marathi_words(rupees)} रुपये"
    if paise:
        return f"{rupee_words} आणि {_MR_0_99[paise]} पैसे फक्त"
    return f"{rupee_words} फक्त"
