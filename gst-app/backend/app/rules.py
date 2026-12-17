"""GST rule values in one place, so they can be updated when the government changes them.

These values change through CBIC notifications. Check them on gst.gov.in and with a
chartered accountant before relying on them; dates are also often extended by notification.
"""

from __future__ import annotations

# --- Return due dates (day of the month after the period, unless noted) -------------
GSTR1_MONTHLY_DAY = 11          # GSTR-1, monthly filers
GSTR1_QRMP_DAY = 13             # GSTR-1, quarterly (QRMP) filers: 13th after the quarter
IFF_DAY = 13                    # Invoice Furnishing Facility, optional, months 1-2 of a quarter
GSTR3B_MONTHLY_DAY = 20         # GSTR-3B, monthly filers
GSTR3B_QRMP_DAY_GROUP_A = 22    # GSTR-3B, QRMP filers in GROUP_A states
GSTR3B_QRMP_DAY_GROUP_B = 24    # GSTR-3B, QRMP filers in all other states
PMT06_DAY = 25                  # QRMP monthly tax payment, months 1-2 of a quarter
CMP08_DAY = 18                  # Composition dealers: CMP-08, 18th after the quarter
GSTR4_DUE = (4, 30)             # Composition annual return: 30 April after the financial year
GSTR9_DUE = (12, 31)            # Annual return: 31 December after the financial year

# GST state codes whose QRMP GSTR-3B is due on the 22nd. All others: 24th.
GROUP_A_STATE_CODES = {
    "22",  # Chhattisgarh
    "23",  # Madhya Pradesh
    "24",  # Gujarat
    "25",  # Daman and Diu
    "26",  # Dadra and Nagar Haveli and Daman and Diu
    "27",  # Maharashtra
    "29",  # Karnataka
    "30",  # Goa
    "31",  # Lakshadweep
    "32",  # Kerala
    "33",  # Tamil Nadu
    "34",  # Puducherry
    "35",  # Andaman and Nicobar Islands
    "36",  # Telangana
    "37",  # Andhra Pradesh
}

# --- Late fees for GSTR-1 / GSTR-3B (CGST + SGST together, rupees) ----------------
LATE_FEE_PER_DAY = 50
LATE_FEE_PER_DAY_NIL = 20
# Maximum late fee per return, by previous-year aggregate turnover.
LATE_FEE_CAP_NIL = 500
LATE_FEE_CAPS = [            # (turnover up to, cap)
    (1_50_00_000, 2_000),    # up to Rs 1.5 crore
    (5_00_00_000, 5_000),    # Rs 1.5 to 5 crore
    (None, 10_000),          # above Rs 5 crore
]
INTEREST_RATE_PER_YEAR = 0.18  # on tax paid late (net cash liability)

# --- Invoices -----------------------------------------------------------------------
COMMON_GST_RATES = {0, 0.1, 0.25, 1, 1.5, 3, 5, 6, 7.5, 12, 18, 28, 40}
INVOICE_NUMBER_MAX_LEN = 16
AMOUNT_TOLERANCE = 1.0       # rupees allowed for rounding
E_INVOICE_TURNOVER_LIMIT = 5_00_00_000
E_WAY_BILL_VALUE_LIMIT = 50_000
