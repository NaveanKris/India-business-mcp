"""Check a GST tax invoice for common mistakes.

The input is what the bill-scanner (OCR) reads off a bill, or what the user types. The
result is a traffic light: green (no problems), yellow (check these), red (do not accept
the bill / claim credit until fixed).
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from india_business_mcp.gst import validate_gstin
from india_business_mcp.states import GST_STATE_CODES
from pydantic import BaseModel, Field

from . import rules

_INVOICE_NO_RE = re.compile(r"^[A-Za-z0-9/\-]+$")


class Invoice(BaseModel):
    supplier_gstin: str = Field(max_length=40, description="GSTIN of the seller.")
    buyer_gstin: str | None = Field(None, max_length=40, description="GSTIN of the buyer (B2B bills).")
    place_of_supply: str | None = Field(
        None, max_length=2, description="2-digit GST state code of the place of supply, e.g. 33 for Tamil Nadu."
    )
    invoice_number: str = Field(max_length=40)
    invoice_date: date
    taxable_value: float = Field(ge=0)
    gst_rate: float | None = Field(None, ge=0, le=100, description="Total GST rate in percent, e.g. 18.")
    cgst: float = Field(0, ge=0)
    sgst: float = Field(0, ge=0, description="SGST or UTGST.")
    igst: float = Field(0, ge=0)
    cess: float = Field(0, ge=0)
    total: float | None = Field(None, ge=0, description="Invoice total as printed.")


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= rules.AMOUNT_TOLERANCE


def check_invoice(inv: Invoice, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    errors: list[str] = []
    warnings: list[str] = []

    # --- GSTINs -------------------------------------------------------------------
    supplier = validate_gstin(inv.supplier_gstin)
    errors += [f"Supplier GSTIN: {e}" for e in supplier["errors"]]
    buyer = validate_gstin(inv.buyer_gstin) if inv.buyer_gstin else None
    if buyer:
        errors += [f"Buyer GSTIN: {e}" for e in buyer["errors"]]
        if buyer["gstin"] == supplier["gstin"]:
            errors.append("Supplier and buyer GSTIN are the same.")
    else:
        warnings.append("No buyer GSTIN on the bill: you cannot claim input tax credit on it.")

    supplier_state = supplier.get("state_code") if supplier["valid_format"] else None
    buyer_state = buyer.get("state_code") if buyer and buyer["valid_format"] else None

    pos = inv.place_of_supply
    if pos is not None:
        pos = pos.zfill(2)
        if pos not in GST_STATE_CODES:
            errors.append(f"Place of supply '{pos}' is not a valid GST state code.")
            pos = None
    if pos is None and inv.place_of_supply is None:
        pos = buyer_state
        if pos:
            warnings.append("Place of supply not given; assumed to be the buyer's state.")
    if pos and buyer_state and pos != buyer_state:
        warnings.append(
            f"Place of supply ({GST_STATE_CODES[pos]}) differs from the buyer's GSTIN state "
            f"({GST_STATE_CODES[buyer_state]}). Check this is correct, e.g. goods shipped elsewhere."
        )

    # --- Tax type: CGST+SGST inside a state, IGST between states ------------------
    has_local = inv.cgst > 0 or inv.sgst > 0
    has_igst = inv.igst > 0
    supply_type = None
    if supplier_state and pos:
        supply_type = "intra-state" if supplier_state == pos else "inter-state"
        if supply_type == "intra-state" and has_igst:
            errors.append("Seller and place of supply are in the same state, so CGST + SGST is due, not IGST.")
        if supply_type == "inter-state" and has_local:
            errors.append("Seller and place of supply are in different states, so IGST is due, not CGST + SGST.")
    if has_local and has_igst:
        errors.append("Bill charges both IGST and CGST/SGST; it should be one or the other.")
    if not _close(inv.cgst, inv.sgst):
        errors.append(f"CGST ({inv.cgst}) and SGST ({inv.sgst}) should be equal.")

    # --- Amounts ------------------------------------------------------------------
    tax = inv.cgst + inv.sgst + inv.igst
    if inv.gst_rate is not None:
        if inv.gst_rate not in rules.COMMON_GST_RATES:
            warnings.append(f"{inv.gst_rate}% is not a common GST rate. Check the rate for this item.")
        expected = inv.taxable_value * inv.gst_rate / 100
        if not _close(tax, expected):
            errors.append(
                f"Tax charged is Rs {tax:.2f}, but {inv.gst_rate}% of Rs {inv.taxable_value:.2f} "
                f"is Rs {expected:.2f}."
            )
    elif inv.taxable_value > 0 and tax > 0:
        implied = round(tax / inv.taxable_value * 100, 2)
        if not any(abs(implied - r) <= 0.1 for r in rules.COMMON_GST_RATES):
            warnings.append(f"Tax works out to {implied}%, which is not a common GST rate.")

    if inv.total is not None:
        expected_total = inv.taxable_value + tax + inv.cess
        if not _close(inv.total, expected_total):
            errors.append(
                f"Total Rs {inv.total:.2f} does not equal taxable value + tax "
                f"(Rs {expected_total:.2f})."
            )

    if tax == 0 and inv.taxable_value > 0:
        warnings.append("No GST charged. Fine for exempt or nil-rated items; otherwise ask the supplier.")

    # --- Invoice number and date --------------------------------------------------
    num = inv.invoice_number.strip()
    if not num:
        errors.append("Invoice number is missing.")
    elif len(num) > rules.INVOICE_NUMBER_MAX_LEN:
        errors.append(f"Invoice number is longer than {rules.INVOICE_NUMBER_MAX_LEN} characters.")
    elif not _INVOICE_NO_RE.match(num):
        errors.append("Invoice number may only use letters, digits, '/' and '-'.")
    if inv.invoice_date > today:
        errors.append("Invoice date is in the future.")

    if inv.taxable_value + tax > rules.E_WAY_BILL_VALUE_LIMIT:
        warnings.append(
            f"Value is over Rs {rules.E_WAY_BILL_VALUE_LIMIT:,}: if goods were moved, an e-way bill is "
            "usually needed."
        )

    status = "red" if errors else ("yellow" if warnings else "green")
    return {
        "status": status,
        "supply_type": supply_type,
        "supplier_state": GST_STATE_CODES.get(supplier_state) if supplier_state else None,
        "place_of_supply": GST_STATE_CODES.get(pos) if pos else None,
        "total_tax": round(tax, 2),
        "errors": errors,
        "warnings": warnings,
        "note": (
            "Offline check of the bill's contents. It does not confirm that the supplier's GSTIN is "
            "active or that the supplier has filed returns; confirm with your CA before filing."
        ),
    }
