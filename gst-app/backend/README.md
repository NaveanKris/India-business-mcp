# GSTMitra API

Backend for the GSTMitra app (see [../PLAN.md](../PLAN.md)). It reuses the validators from `india_business_mcp` in this repository.

## Run

```bash
cd gst-app/backend
uv sync --extra dev
uv run uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs to try the endpoints.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/v1/check/gstin` | Offline GSTIN check (format, state, PAN, check digit) |
| POST | `/v1/check/pan` | Offline PAN check |
| GET | `/v1/ifsc/{code}` | Bank and branch for an IFSC |
| POST | `/v1/invoices/check` | Check a bill; returns `green`, `yellow` or `red` with reasons |
| GET | `/v1/deadlines?filing=monthly\|quarterly\|composition&gstin=...&months=3` | Upcoming return due dates |
| POST | `/v1/late-fee` | Late fee and interest estimate for GSTR-1 / GSTR-3B |

Example bill check:

```bash
curl -X POST localhost:8000/v1/invoices/check -H 'content-type: application/json' -d '{
  "supplier_gstin": "27AAPFU0939F1ZV", "buyer_gstin": "29AAGCB7383J1Z4", "place_of_supply": "29",
  "invoice_number": "INV/001", "invoice_date": "2026-12-01",
  "taxable_value": 1000, "gst_rate": 18, "cgst": 90, "sgst": 90, "total": 1180 }'
```

Returns `red`: a Maharashtra seller billing a Karnataka buyer must charge IGST, not CGST + SGST.

## Rules

All GST values (due dates, late fees, caps, rates, limits) are in `app/rules.py`. They change by government notification, so check them on gst.gov.in and with a CA.

## Tests

```bash
uv run pytest -q
```

## Not built yet
- Bill scanner (photo → fields) with the Claude API
- Notice explainer
- Users, login (phone OTP) and PostgreSQL storage
- WhatsApp / push reminders
- Live GSTIN status through a GSP API
