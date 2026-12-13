"""Offline checks for company and tax registration numbers: CIN, TAN and Udyam (MSME).

None of these numbers has a published check digit, so these are structure checks:
they catch wrong lengths, swapped letters and digits, and impossible values, and
decode what the number says. They do not prove that the number was issued.
"""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any

from .gst import normalise

# --------------------------------------------------------------------------- CIN
#
# A Corporate Identity Number (CIN) is 21 characters, e.g. L17110MH1973PLC019786:
#     1 letter    L = listed on a stock exchange, U = unlisted
#     5 digits    industry (NIC code)
#     2 letters   state of the Registrar of Companies (registered office)
#     4 digits    year of incorporation
#     3 letters   type of company
#     6 digits    registration number

_CIN_RE = re.compile(r"^[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$")

CIN_STATE_CODES: dict[str, str] = {
    "AN": "Andaman and Nicobar Islands",
    "AP": "Andhra Pradesh",
    "AR": "Arunachal Pradesh",
    "AS": "Assam",
    "BR": "Bihar",
    "CH": "Chandigarh",
    "CT": "Chhattisgarh",
    "DD": "Daman and Diu",
    "DL": "Delhi",
    "DN": "Dadra and Nagar Haveli",
    "GA": "Goa",
    "GJ": "Gujarat",
    "HP": "Himachal Pradesh",
    "HR": "Haryana",
    "JH": "Jharkhand",
    "JK": "Jammu and Kashmir",
    "KA": "Karnataka",
    "KL": "Kerala",
    "LD": "Lakshadweep",
    "MH": "Maharashtra",
    "ML": "Meghalaya",
    "MN": "Manipur",
    "MP": "Madhya Pradesh",
    "MZ": "Mizoram",
    "NL": "Nagaland",
    "OR": "Odisha",
    "PB": "Punjab",
    "PY": "Puducherry",
    "RJ": "Rajasthan",
    "SK": "Sikkim",
    "TG": "Telangana",
    "TN": "Tamil Nadu",
    "TR": "Tripura",
    "UP": "Uttar Pradesh",
    "UR": "Uttarakhand",
    "WB": "West Bengal",
}

CIN_COMPANY_TYPES: dict[str, str] = {
    "PLC": "Public limited company",
    "PTC": "Private limited company",
    "OPC": "One Person Company",
    "GOI": "Company owned by the Government of India",
    "SGC": "Company owned by a State Government",
    "FLC": "Public company, subsidiary of a foreign company",
    "FTC": "Private company, subsidiary of a foreign company",
    "NPL": "Not-for-profit (Section 8) company",
    "GAP": "Public company limited by guarantee",
    "GAT": "Private company limited by guarantee",
    "ULL": "Public unlimited company",
    "ULT": "Private unlimited company",
}

CIN_NOTE = (
    "Offline structure check. CINs have no check digit, so this cannot catch every typo, "
    "and it does not confirm that the company exists or is active (that needs the MCA portal)."
)


def validate_cin(cin: str) -> dict[str, Any]:
    value = normalise(cin)
    errors: list[str] = []
    warnings: list[str] = []
    result: dict[str, Any] = {"input": cin, "cin": value}

    if len(value) != 21:
        errors.append(f"CIN must be 21 characters; got {len(value)}.")
    elif not _CIN_RE.match(value):
        errors.append(
            "CIN must be L or U, 5 digits, 2 letters, 4 digits, 3 letters, 6 digits "
            "(e.g. L17110MH1973PLC019786)."
        )
    if errors:
        result.update(valid_format=False, errors=errors, warnings=warnings, note=CIN_NOTE)
        return result

    listing, industry, state_code, year, ctype, reg_no = value[0], value[1:6], value[6:8], value[8:12], value[12:15], value[15:]

    state = CIN_STATE_CODES.get(state_code)
    if state is None:
        warnings.append(f"State code '{state_code}' is not in this server's list of Registrar of Companies codes.")
    company_type = CIN_COMPANY_TYPES.get(ctype)
    if company_type is None:
        warnings.append(f"Company type '{ctype}' is not in this server's list of CIN company types.")
    this_year = _dt.date.today().year
    if not 1850 <= int(year) <= this_year:
        errors.append(f"Year of incorporation {year} is not possible (must be 1850-{this_year}).")
    if int(reg_no) == 0:
        errors.append("Registration number cannot be 000000.")

    result.update(
        valid_format=not errors,
        listed=listing == "L",
        listing_status="Listed" if listing == "L" else "Unlisted",
        industry_code=industry,
        state_code=state_code,
        state=state,
        year_of_incorporation=int(year),
        company_type_code=ctype,
        company_type=company_type,
        registration_number=reg_no,
        errors=errors,
        warnings=warnings,
        note=CIN_NOTE,
    )
    return result


# --------------------------------------------------------------------------- TAN
#
# A Tax Deduction and Collection Account Number (TAN) is 10 characters, e.g. MUMA12345B:
#     3 letters   jurisdiction code of the issuing tax office
#     1 letter    first letter of the deductor's name
#     5 digits
#     1 letter

_TAN_RE = re.compile(r"^[A-Z]{4}[0-9]{5}[A-Z]$")


def validate_tan(tan: str) -> dict[str, Any]:
    value = normalise(tan)
    errors: list[str] = []
    if len(value) != 10:
        errors.append(f"TAN must be 10 characters; got {len(value)}.")
    elif not _TAN_RE.match(value):
        errors.append("TAN must be 4 letters, 5 digits, then 1 letter (e.g. MUMA12345B).")
    ok = not errors
    return {
        "input": tan,
        "tan": value,
        "valid_format": ok,
        "jurisdiction_code": value[:3] if ok else None,
        "name_initial": value[3] if ok else None,
        "errors": errors,
        "note": "Format check only. TANs have no check digit, and this does not confirm that the TAN was issued.",
    }


# ------------------------------------------------------------------------- Udyam
#
# A Udyam Registration Number (MSME) looks like UDYAM-MH-26-0012345:
#     UDYAM, 2-letter state code, 2-digit district code, 7-digit serial number.

_UDYAM_RE = re.compile(r"^UDYAM([A-Z]{2})([0-9]{2})([0-9]{7})$")


def validate_udyam(udyam: str) -> dict[str, Any]:
    compact = normalise(udyam)
    errors: list[str] = []
    m = _UDYAM_RE.match(compact)
    if not compact.startswith("UDYAM"):
        errors.append("Udyam Registration Number must start with 'UDYAM'.")
    elif not m:
        errors.append("Udyam Registration Number must look like UDYAM-XX-00-0000000 (state letters, district digits, serial).")
    elif int(m.group(3)) == 0:
        errors.append("Serial number cannot be 0000000.")
    return {
        "input": udyam,
        "udyam": f"UDYAM-{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else compact,
        "valid_format": not errors,
        "state_code": m.group(1) if m else None,
        "district_code": m.group(2) if m else None,
        "errors": errors,
        "note": "Format check only. It does not confirm that the enterprise is registered under Udyam.",
    }
