"""GSTMitra API: GST compliance checks for small businesses.

Run:  uv run uvicorn app.main:app --reload
Docs: http://127.0.0.1:8000/docs
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from india_business_mcp.banks import check_ifsc_format
from india_business_mcp.gst import validate_gstin, validate_pan
from india_business_mcp.sources import Sources, SourceUnavailable
from pydantic import BaseModel, Field

from .deadlines import FilingType, late_fee, upcoming_deadlines
from .invoice_check import Invoice, check_invoice

__version__ = "0.1.0"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.sources = Sources()
    yield
    await app.state.sources.aclose()


app = FastAPI(
    title="GSTMitra API",
    version=__version__,
    description="GST compliance checks for small Indian businesses: GSTIN, invoices, due dates and late fees.",
    lifespan=lifespan,
)


class GstinIn(BaseModel):
    gstin: str = Field(max_length=40)


class PanIn(BaseModel):
    pan: str = Field(max_length=30)


class LateFeeIn(BaseModel):
    due_date: date
    filed_on: date
    nil_return: bool = False
    turnover: float | None = Field(None, ge=0, description="Previous year's aggregate turnover in rupees.")
    tax_due: float = Field(0, ge=0, description="Tax to be paid in cash, for interest.")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/v1/check/gstin")
def check_gstin(body: GstinIn) -> dict[str, Any]:
    """Offline GSTIN check: format, state code, embedded PAN and check digit."""
    return validate_gstin(body.gstin)


@app.post("/v1/check/pan")
def check_pan(body: PanIn) -> dict[str, Any]:
    return validate_pan(body.pan)


@app.get("/v1/ifsc/{code}")
async def ifsc(code: str) -> dict[str, Any]:
    """Bank and branch details for an IFSC."""
    fmt = check_ifsc_format(code)
    if not fmt["valid_format"]:
        raise HTTPException(422, detail=fmt["errors"])
    try:
        branch = await app.state.sources.ifsc(fmt["ifsc"])
    except SourceUnavailable as e:
        raise HTTPException(503, detail=str(e)) from e
    if branch is None:
        raise HTTPException(404, detail=f"No bank branch found for IFSC {fmt['ifsc']}.")
    return branch


@app.post("/v1/invoices/check")
def invoices_check(invoice: Invoice) -> dict[str, Any]:
    """Check a bill: GSTINs, CGST/SGST vs IGST, tax maths, totals, invoice number and date."""
    return check_invoice(invoice)


@app.get("/v1/deadlines")
def deadlines(
    filing: FilingType = FilingType.monthly,
    gstin: str | None = Query(None, max_length=40, description="Used to pick the state-specific due date."),
    start: date | None = None,
    months: int = Query(3, ge=1, le=24),
) -> dict[str, Any]:
    """Upcoming GST return due dates."""
    state_code = None
    if gstin:
        g = validate_gstin(gstin)
        if not g["valid_format"]:
            raise HTTPException(422, detail=g["errors"])
        state_code = g["state_code"]
    items = upcoming_deadlines(filing, state_code, start, months)
    return {
        "filing": filing.value,
        "deadlines": [d.to_dict() for d in items],
        "note": "Due dates are often extended by government notification. Check gst.gov.in.",
    }


@app.post("/v1/late-fee")
def late_fee_estimate(body: LateFeeIn) -> dict[str, Any]:
    """Estimate the late fee and interest for filing GSTR-1 / GSTR-3B late."""
    return late_fee(body.due_date, body.filed_on, body.nil_return, body.turnover, body.tax_due)
