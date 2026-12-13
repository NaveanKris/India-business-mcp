"""Offline GSTIN and PAN validation. No network calls.

A GSTIN is 15 characters:
    2 digits   state code
    10 chars   PAN of the business
    1 char     entity number for that PAN in that state (1-9, then A-Z)
    1 char     'Z' for normal taxpayers
    1 char     check character (mod-36 Luhn)

Passing these checks means the number is *well formed*. It does not prove that the
GSTIN is registered or active; that needs the GST portal or a licensed GSP API.
"""

from __future__ import annotations

import re
from typing import Any

from .states import GST_STATE_CODES, PAN_HOLDER_TYPES

_CHARSET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

GSTIN_NOTE = (
    "Offline check of format, state code, embedded PAN and check digit. "
    "It does not confirm that the GSTIN is registered, active or belongs to a named business."
)


def normalise(value: str) -> str:
    """Upper-case and drop spaces, dashes and dots that people paste in."""
    return re.sub(r"[\s\-.]", "", value or "").upper()


def gstin_check_char(first14: str) -> str:
    """Compute the 15th (check) character of a GSTIN from its first 14 characters."""
    if len(first14) != 14 or any(c not in _CHARSET for c in first14):
        raise ValueError("need 14 characters from 0-9 and A-Z")
    mod = len(_CHARSET)
    total = 0
    factor = 2
    for ch in reversed(first14):
        addend = factor * _CHARSET.index(ch)
        factor = 1 if factor == 2 else 2
        total += addend // mod + addend % mod
    return _CHARSET[(mod - total % mod) % mod]


def validate_pan(pan: str) -> dict[str, Any]:
    value = normalise(pan)
    errors: list[str] = []
    if len(value) != 10:
        errors.append(f"PAN must be 10 characters; got {len(value)}.")
    elif not _PAN_RE.match(value):
        errors.append("PAN must be 5 letters, 4 digits, then 1 letter (e.g. ABCDE1234F).")
    holder = PAN_HOLDER_TYPES.get(value[3]) if len(value) >= 4 else None
    if not errors and holder is None:
        errors.append(f"4th character '{value[3]}' is not a known PAN holder type.")
    return {
        "input": pan,
        "pan": value,
        "valid_format": not errors,
        "holder_type": holder,
        "errors": errors,
        "note": "Format check only. It does not confirm that the PAN exists or who holds it.",
    }


def validate_gstin(gstin: str) -> dict[str, Any]:
    value = normalise(gstin)
    errors: list[str] = []
    warnings: list[str] = []
    result: dict[str, Any] = {"input": gstin, "gstin": value}

    if len(value) != 15:
        errors.append(f"GSTIN must be 15 characters; got {len(value)}.")
        result.update(valid_format=False, errors=errors, warnings=warnings, note=GSTIN_NOTE)
        return result
    bad = sorted({c for c in value if c not in _CHARSET})
    if bad:
        errors.append(f"Only 0-9 and A-Z are allowed; found {''.join(bad)!r}.")
        result.update(valid_format=False, errors=errors, warnings=warnings, note=GSTIN_NOTE)
        return result

    state_code, pan, entity, default_char, check = value[:2], value[2:12], value[12], value[13], value[14]

    state = GST_STATE_CODES.get(state_code)
    if state is None:
        errors.append(f"State code '{state_code}' is not a valid GST state code.")

    pan_result = validate_pan(pan)
    if not pan_result["valid_format"]:
        errors.extend(f"Embedded PAN: {e}" for e in pan_result["errors"])

    if entity == "0":
        errors.append("13th character (entity number) cannot be 0.")
    if default_char != "Z":
        warnings.append(
            f"14th character is '{default_char}', not 'Z'. Normal taxpayers have 'Z'; "
            "special registrations (e.g. TDS/TCS, UN bodies) use other formats."
        )

    expected = gstin_check_char(value[:14])
    checksum_ok = expected == check
    if not checksum_ok:
        errors.append(f"Check digit mismatch: expected '{expected}', found '{check}'. Likely a typo.")

    if not errors and not _GSTIN_RE.match(value):
        warnings.append("Structure is unusual for a regular taxpayer GSTIN.")

    result.update(
        valid_format=not errors,
        checksum_ok=checksum_ok,
        state_code=state_code,
        state=state,
        pan=pan,
        pan_holder_type=pan_result["holder_type"],
        entity_number=entity,
        errors=errors,
        warnings=warnings,
        note=GSTIN_NOTE,
    )
    return result
