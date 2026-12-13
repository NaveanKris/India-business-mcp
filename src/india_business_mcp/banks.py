"""IFSC format checks and an offline list of common bank codes.

An IFSC is 11 characters: 4-letter bank code, a '0', then a 6-character branch code.
The offline list below only names the bank for well-known codes; branch details need
the live lookup (Razorpay's free IFSC API, built from RBI and NPCI lists).
"""

from __future__ import annotations

import re
from typing import Any

IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")

COMMON_BANK_CODES: dict[str, str] = {
    "SBIN": "State Bank of India",
    "HDFC": "HDFC Bank",
    "ICIC": "ICICI Bank",
    "UTIB": "Axis Bank",
    "KKBK": "Kotak Mahindra Bank",
    "PUNB": "Punjab National Bank",
    "BARB": "Bank of Baroda",
    "CNRB": "Canara Bank",
    "UBIN": "Union Bank of India",
    "IDIB": "Indian Bank",
    "IOBA": "Indian Overseas Bank",
    "BKID": "Bank of India",
    "MAHB": "Bank of Maharashtra",
    "UCBA": "UCO Bank",
    "CBIN": "Central Bank of India",
    "PSIB": "Punjab & Sind Bank",
    "IBKL": "IDBI Bank",
    "YESB": "Yes Bank",
    "INDB": "IndusInd Bank",
    "IDFB": "IDFC First Bank",
    "FDRL": "Federal Bank",
    "KVBL": "Karur Vysya Bank",
    "CIUB": "City Union Bank",
    "TMBL": "Tamilnad Mercantile Bank",
    "SIBL": "South Indian Bank",
    "KARB": "Karnataka Bank",
    "RATN": "RBL Bank",
    "BDBL": "Bandhan Bank",
    "AUBL": "AU Small Finance Bank",
    "ESFB": "Equitas Small Finance Bank",
    "UJVN": "Ujjivan Small Finance Bank",
    "DLXB": "Dhanlaxmi Bank",
    "JAKA": "Jammu & Kashmir Bank",
    "HSBC": "HSBC",
    "SCBL": "Standard Chartered Bank",
    "CITI": "Citibank",
    "DBSS": "DBS Bank India",
    "IPOS": "India Post Payments Bank",
    "AIRP": "Airtel Payments Bank",
}


def check_ifsc_format(ifsc: str) -> dict[str, Any]:
    value = re.sub(r"[\s\-.]", "", ifsc or "").upper()
    errors: list[str] = []
    if len(value) != 11:
        errors.append(f"IFSC must be 11 characters; got {len(value)}.")
    elif not IFSC_RE.match(value):
        if not value[:4].isalpha():
            errors.append("First 4 characters (bank code) must be letters.")
        if value[4] != "0":
            errors.append("5th character must be the digit 0.")
        if not value[5:].isalnum():
            errors.append("Last 6 characters (branch code) must be letters or digits.")
    bank_code = value[:4] if len(value) >= 4 else None
    return {
        "input": ifsc,
        "ifsc": value,
        "valid_format": not errors,
        "bank_code": bank_code,
        "bank_name_offline": COMMON_BANK_CODES.get(bank_code or ""),
        "errors": errors,
    }
