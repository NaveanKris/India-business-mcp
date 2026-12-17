from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.deadlines import FilingType, late_fee, upcoming_deadlines
from app.invoice_check import Invoice, check_invoice
from app.main import app

MH = "27AAPFU0939F1ZV"  # Maharashtra
KA = "29AAGCB7383J1Z4"  # Karnataka
TODAY = date(2026, 12, 17)


def bill(**kw):
    base = dict(
        supplier_gstin=MH, buyer_gstin=KA, place_of_supply="29", invoice_number="INV/001",
        invoice_date=date(2026, 12, 1), taxable_value=1000, gst_rate=18, igst=180, total=1180,
    )
    base.update(kw)
    return Invoice(**base)


# ---------------------------------------------------------------- invoices
def test_good_interstate_bill_is_green():
    r = check_invoice(bill(), TODAY)
    assert r["status"] == "green", r
    assert r["supply_type"] == "inter-state"


def test_cgst_sgst_on_interstate_bill_is_red():
    r = check_invoice(bill(igst=0, cgst=90, sgst=90), TODAY)
    assert r["status"] == "red"
    assert any("IGST is due" in e for e in r["errors"])


def test_igst_on_intrastate_bill_is_red():
    r = check_invoice(bill(place_of_supply="27", buyer_gstin="27AAGCB7383J1Z8"), TODAY)
    assert r["errors"] == ["Seller and place of supply are in the same state, so CGST + SGST is due, not IGST."]


def test_wrong_tax_and_total():
    r = check_invoice(bill(igst=150, total=1200), TODAY)
    assert any("Tax charged" in e for e in r["errors"])
    assert any("does not equal" in e for e in r["errors"])


def test_bad_gstin_and_future_date():
    r = check_invoice(bill(supplier_gstin="27AAPFU0939F1ZW", invoice_date=date(2027, 1, 5)), TODAY)
    assert any("Supplier GSTIN" in e for e in r["errors"])
    assert any("future" in e for e in r["errors"])


def test_missing_buyer_gstin_is_yellow():
    r = check_invoice(bill(buyer_gstin=None), TODAY)
    assert r["status"] == "yellow"


def test_long_invoice_number():
    r = check_invoice(bill(invoice_number="A" * 17), TODAY)
    assert any("longer than 16" in e for e in r["errors"])


# --------------------------------------------------------------- deadlines
def test_monthly_deadlines():
    ds = upcoming_deadlines(FilingType.monthly, None, TODAY, 1)
    got = {(d.form, d.due_date) for d in ds}
    assert ("GSTR-3B", date(2026, 12, 20)) in got
    assert ("GSTR-9", date(2026, 12, 31)) in got
    assert ("GSTR-1", date(2027, 1, 11)) in got
    assert ("GSTR-3B", date(2027, 1, 20)) in got


@pytest.mark.parametrize("state,day", [("33", 22), ("09", 24)])
def test_qrmp_3b_day_depends_on_state(state, day):
    ds = upcoming_deadlines(FilingType.quarterly, state, TODAY, 2)
    assert any(d.form == "GSTR-3B" and d.due_date == date(2027, 1, day) for d in ds)


def test_composition_deadlines():
    ds = upcoming_deadlines(FilingType.composition, None, date(2027, 1, 1), 4)
    forms = {(d.form, d.due_date) for d in ds}
    assert ("CMP-08", date(2027, 1, 18)) in forms
    assert ("GSTR-4", date(2027, 4, 30)) in forms


def test_late_fee_caps():
    assert late_fee(date(2026, 11, 20), date(2026, 11, 20))["late_fee"] == 0
    assert late_fee(date(2026, 11, 20), date(2026, 11, 30), turnover=1e7)["late_fee"] == 500
    assert late_fee(date(2026, 1, 20), date(2026, 11, 20), turnover=1e7)["late_fee"] == 2000
    assert late_fee(date(2026, 1, 20), date(2026, 11, 20), turnover=3e7)["late_fee"] == 5000
    assert late_fee(date(2026, 1, 20), date(2026, 11, 20), nil_return=True)["late_fee"] == 500


# --------------------------------------------------------------------- API
@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_api_endpoints(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.post("/v1/check/gstin", json={"gstin": MH}).json()["valid_format"] is True
    assert client.post("/v1/check/pan", json={"pan": "AAPFU0939F"}).json()["valid_format"] is True
    r = client.post("/v1/invoices/check", json={
        "supplier_gstin": MH, "buyer_gstin": KA, "place_of_supply": "29", "invoice_number": "INV/001",
        "invoice_date": "2026-12-01", "taxable_value": 1000, "gst_rate": 18, "igst": 180, "total": 1180,
    })
    assert r.status_code == 200 and r.json()["status"] in {"green", "yellow"}
    r = client.get("/v1/deadlines", params={"filing": "quarterly", "gstin": "33AAACH7409R1Z8", "start": "2026-12-17"})
    assert any(d["form"] == "GSTR-3B" and d["due_date"] == "2027-01-22" for d in r.json()["deadlines"])
    assert client.get("/v1/deadlines", params={"gstin": "BAD"}).status_code == 422
    r = client.post("/v1/late-fee", json={"due_date": "2026-11-20", "filed_on": "2026-11-30", "turnover": 1e7})
    assert r.json()["late_fee"] == 500
    assert client.get("/v1/ifsc/XYZ").status_code == 422
