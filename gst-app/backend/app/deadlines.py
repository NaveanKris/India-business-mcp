"""GST return due dates and late-fee estimates."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from enum import Enum
from typing import Any

from . import rules

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


class FilingType(str, Enum):
    monthly = "monthly"          # regular taxpayer filing every month
    quarterly = "quarterly"      # QRMP scheme
    composition = "composition"  # composition dealer


@dataclass
class Deadline:
    form: str
    period: str
    due_date: date
    optional: bool = False
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["due_date"] = self.due_date.isoformat()
        return d


def _add_months(year: int, month: int, n: int) -> tuple[int, int]:
    idx = year * 12 + (month - 1) + n
    return idx // 12, idx % 12 + 1


def _fy_label(fy_start_year: int) -> str:
    return f"FY {fy_start_year}-{str(fy_start_year + 1)[-2:]}"


def _all_deadlines(filing: FilingType, state_code: str | None, start: date, end: date) -> list[Deadline]:
    out: list[Deadline] = []
    # Walk every month from 16 months before `start` (annual returns fall due long after
    # the period) until `end`.
    y, m = _add_months(start.year, start.month, -16)
    while (y, m) <= (end.year, end.month):
        period = f"{MONTHS[m - 1]} {y}"
        ny, nm = _add_months(y, m, 1)
        quarter_end = m in (3, 6, 9, 12)
        quarter_label = f"{MONTHS[m - 3]}-{MONTHS[m - 1]} {y}"

        if filing is FilingType.monthly:
            out.append(Deadline("GSTR-1", period, date(ny, nm, rules.GSTR1_MONTHLY_DAY)))
            out.append(Deadline("GSTR-3B", period, date(ny, nm, rules.GSTR3B_MONTHLY_DAY)))
        elif filing is FilingType.quarterly:
            if quarter_end:
                day = (
                    rules.GSTR3B_QRMP_DAY_GROUP_A
                    if state_code in rules.GROUP_A_STATE_CODES
                    else rules.GSTR3B_QRMP_DAY_GROUP_B
                )
                note = "" if state_code else "Due on the 22nd or 24th depending on your state; give a GSTIN to know which."
                out.append(Deadline("GSTR-1", quarter_label, date(ny, nm, rules.GSTR1_QRMP_DAY)))
                out.append(Deadline("GSTR-3B", quarter_label, date(ny, nm, day), note=note))
            else:
                out.append(Deadline("IFF", period, date(ny, nm, rules.IFF_DAY), optional=True,
                                    note="Optional: upload B2B invoices so buyers get credit sooner."))
                out.append(Deadline("PMT-06", period, date(ny, nm, rules.PMT06_DAY),
                                    note="Monthly tax payment under QRMP."))
        else:  # composition
            if quarter_end:
                out.append(Deadline("CMP-08", quarter_label, date(ny, nm, rules.CMP08_DAY)))

        if m == 3:  # financial year ends in March
            fy = _fy_label(y - 1)
            if filing is FilingType.composition:
                out.append(Deadline("GSTR-4", fy, date(y, *rules.GSTR4_DUE)))
            else:
                out.append(Deadline("GSTR-9", fy, date(y, *rules.GSTR9_DUE),
                                    note="Optional for turnover up to Rs 2 crore; check current rules."))
        y, m = ny, nm

    return sorted((d for d in out if start <= d.due_date <= end), key=lambda d: (d.due_date, d.form))


def upcoming_deadlines(
    filing: FilingType, state_code: str | None = None, start: date | None = None, months: int = 3
) -> list[Deadline]:
    """Deadlines due from `start` (default today) up to `months` months ahead."""
    start = start or date.today()
    # End on the last day of the month `months` months from now.
    ny, nm = _add_months(start.year, start.month, months + 1)
    end = date.fromordinal(date(ny, nm, 1).toordinal() - 1)
    return _all_deadlines(filing, state_code, start, end)


def late_fee(
    due: date,
    filed_on: date,
    nil_return: bool = False,
    turnover: float | None = None,
    tax_due: float = 0.0,
) -> dict[str, Any]:
    """Estimate the late fee for GSTR-1 / GSTR-3B and interest on tax paid late."""
    days = max(0, (filed_on - due).days)
    per_day = rules.LATE_FEE_PER_DAY_NIL if nil_return else rules.LATE_FEE_PER_DAY
    if nil_return:
        cap = rules.LATE_FEE_CAP_NIL
    elif turnover is None:
        cap = rules.LATE_FEE_CAPS[-1][1]
    else:
        cap = next(c for limit, c in rules.LATE_FEE_CAPS if limit is None or turnover <= limit)
    fee = min(days * per_day, cap)
    interest = round(tax_due * rules.INTEREST_RATE_PER_YEAR * days / 365, 2) if days else 0.0
    return {
        "days_late": days,
        "late_fee": fee,
        "late_fee_per_day": per_day,
        "late_fee_cap": cap,
        "interest": interest,
        "total": round(fee + interest, 2),
        "note": (
            "Estimate only. Late fee is split equally between CGST and SGST. Interest is 18% a year "
            "on tax paid in cash after the due date. Rates and caps change by notification."
            + (" Turnover not given, so the highest cap was used." if turnover is None and not nil_return else "")
        ),
    }
