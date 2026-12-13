# india-business-mcp

[![PyPI](https://img.shields.io/pypi/v/india-business-mcp)](https://pypi.org/project/india-business-mcp/)
[![Python versions](https://img.shields.io/pypi/pyversions/india-business-mcp)](https://pypi.org/project/india-business-mcp/)
[![tests](https://github.com/NaveanKris/India-business-mcp/actions/workflows/tests.yml/badge.svg)](https://github.com/NaveanKris/India-business-mcp/actions/workflows/tests.yml)
[![live APIs](https://github.com/NaveanKris/India-business-mcp/actions/workflows/live.yml/badge.svg)](https://github.com/NaveanKris/India-business-mcp/actions/workflows/live.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

<!-- mcp-name: io.github.NaveanKris/india-business-mcp -->

An [MCP](https://modelcontextprotocol.io) server that lets Claude (or any MCP client) check Indian business details: **GSTIN, PAN, CIN, TAN, Udyam (MSME) numbers, IFSC bank codes and PIN codes**.

Ask things like:

> "Is 27AAPFU0939F1ZV a valid GSTIN, and which state is it from?"
> "Which bank and branch is HDFC0000001? Does it support RTGS?"
> "What does CIN L17110MH1973PLC019786 tell me about the company?"
> "Check this vendor: GSTIN 29AAGCB7383J1Z4, bank IFSC HDFC0000001, address PIN 600004."

The last one is flagged, because the GSTIN is registered in Karnataka but the PIN code is in Tamil Nadu.

## Tools

| Tool | What it does | Network |
|---|---|---|
| `validate_gstin` | Checks length, state code, embedded PAN, entity number and the mod-36 check digit. Returns the state and PAN holder type. | Offline |
| `validate_pan` | Checks PAN format and decodes the holder type (company, firm, individual, trust...). | Offline |
| `validate_cin` | Checks a company's Corporate Identity Number and decodes it: listed or unlisted, industry (NIC) code, state of registration, year of incorporation, company type (private, public, OPC, government, Section 8...). | Offline |
| `validate_tan` | Checks TAN (tax deduction account number) format and returns the jurisdiction code. | Offline |
| `validate_udyam` | Checks a Udyam (MSME) Registration Number such as `UDYAM-MH-26-0012345` and returns its state and district codes. | Offline |
| `lookup_ifsc` | Bank, branch, address, MICR, SWIFT, and NEFT / RTGS / IMPS / UPI support for an IFSC. | Razorpay IFSC API |
| `lookup_pincode` | Post offices, district, division and state for a PIN code. | PostalPinCode API, or a local CSV |
| `find_post_office` | Find post offices and their PIN codes by name. | PostalPinCode API, or a local CSV |
| `verify_business_details` | Onboarding check: validates any mix of GSTIN, PAN, CIN, TAN, Udyam, IFSC and PIN code, then cross-checks them (PAN inside the GSTIN, GSTIN state vs address state, company registration state, bank branch state). | Uses the above |

Resources: `india://gst/state-codes` (GST state code table) and `india://postal/zones` (what the first PIN digit means).

All tools are read-only. Invalid input is reported as `valid_format: false` with readable `errors`, not as a crash. If an upstream service is down, the tool returns an error message that still says what could be checked offline, and `verify_business_details` carries on and marks `all_checks_ran: false`. Even then, a GSTIN state that does not match the postal zone of the PIN code (its first digit) is still flagged.

## Demo

`validate_gstin("27AAPFU0939F1ZV")`

```json
{
  "gstin": "27AAPFU0939F1ZV",
  "valid_format": true,
  "checksum_ok": true,
  "state_code": "27",
  "state": "Maharashtra",
  "pan": "AAPFU0939F",
  "pan_holder_type": "Firm / Limited Liability Partnership",
  "entity_number": "1",
  "errors": [],
  "warnings": [],
  "note": "Offline check of format, state code, embedded PAN and check digit. It does not confirm that the GSTIN is registered, active or belongs to a named business."
}
```

One wrong character, `validate_gstin("27AAPFU0939F1ZW")`:

```json
{ "valid_format": false, "errors": ["Check digit mismatch: expected 'V', found 'W'. Likely a typo."] }
```

`lookup_ifsc("HDFC0000001")` (fields as returned; values come live from the API):

```json
{
  "ifsc": "HDFC0000001", "valid_format": true, "found": true, "source": "ifsc.razorpay.com",
  "bank": "HDFC Bank", "bank_code": "HDFC", "branch": "...", "address": "...",
  "city": "...", "district": "...", "state": "MAHARASHTRA", "micr": "...", "swift": "...",
  "payment_systems": { "neft": true, "rtgs": true, "imps": true, "upi": true }
}
```

`lookup_pincode("600004")`:

```json
{
  "pincode": "600004", "valid_format": true, "found": true,
  "postal_zone": "Southern: Tamil Nadu, Kerala, Puducherry, Lakshadweep",
  "state": "Tamil Nadu", "districts": ["Chennai"], "post_office_count": 2,
  "post_offices": [{ "name": "...", "branch_type": "...", "delivery": "...", "district": "Chennai", "state": "Tamil Nadu" }]
}
```

`verify_business_details(gstin="29AAGCB7383J1Z4", pincode="600004")`, summary part:

```json
{
  "ok": false,
  "all_checks_ran": true,
  "issues": ["GSTIN is registered in Karnataka but the PIN code is in Tamil Nadu. A GSTIN only covers one state."],
  "warnings": [],
  "states_seen": { "GSTIN": "Karnataka", "PIN code": "Tamil Nadu" }
}
```

Add `ifsc=` and the bank branch's state is compared too (a different state is only a warning, since many businesses bank elsewhere).

Run `python scripts/demo.py` to start the server over stdio and call every tool yourself.

## Setup

Requires Python 3.10+.

From PyPI:

```bash
uvx india-business-mcp       # or: pip install india-business-mcp && india-business-mcp
```

From source:

```bash
git clone <this repo> && cd mcp-india-business
uv sync --extra dev          # or: python -m venv .venv && .venv/bin/pip install -e ".[dev]"
uv run india-business-mcp    # starts on stdio
```

HTTP instead of stdio:

```bash
uv run india-business-mcp --transport streamable-http --port 8000   # endpoint: http://127.0.0.1:8000/mcp
```

Docker:

```bash
docker build -t india-business-mcp .
docker run -i --rm india-business-mcp
```

### Claude Desktop

**Easiest: one-click extension.** Download `india-business-mcp-<version>.mcpb` from the [latest release](https://github.com/NaveanKris/India-business-mcp/releases/latest) and double-click it (or drag it into Claude Desktop's Settings > Extensions). Nothing else to install. The extension settings let you pick optional local IFSC and PIN code data files for offline lookups.

**Or by config file.** Add this to `claude_desktop_config.json` (Settings > Developer > Edit Config), then restart Claude Desktop:

```json
{
  "mcpServers": {
    "india-business": {
      "command": "uvx",
      "args": ["india-business-mcp"]
    }
  }
}
```

To run from a local checkout instead, use `"args": ["--from", "/ABSOLUTE/PATH/TO/India-business-mcp", "india-business-mcp"]`.

A Docker version is in `examples/claude_desktop_config.docker.json`.

### Claude Code

```bash
claude mcp add india-business -- uvx india-business-mcp
```

Or open this folder in Claude Code; the included `.mcp.json` registers the server for the project.

### Configuration

| Variable | Default | Use |
|---|---|---|
| `IFSC_API_BASE` | `https://ifsc.razorpay.com` | Point at a self-hosted [razorpay/ifsc-api](https://github.com/razorpay/ifsc-api). |
| `PINCODE_API_BASE` | `https://api.postalpincode.in` | Alternative PIN code API with the same response shape. |
| `INDIA_PINCODE_CSV` | unset | Path to the government "All India Pincode Directory" CSV. When set, PIN code tools work fully offline from this file. |
| `INDIA_IFSC_CSV` | unset | Path to Razorpay's `IFSC.csv` (download it from the [razorpay/ifsc releases](https://github.com/razorpay/ifsc/releases/latest)). When set, `lookup_ifsc` works fully offline from this file: about 180,000 branches, loaded in under a second, with only a small index kept in memory. |

If a data file cannot be loaded, the server keeps running on the online service and says so in a `setup_warnings` field of the lookup results.

## Data sources and licences

| Data | Source | Licence / terms |
|---|---|---|
| GSTIN, PAN | Offline rules: GST state codes, PAN structure, GSTIN check digit (mod-36 Luhn). | Rules implemented in this repo (MIT). |
| CIN, TAN, Udyam | Offline rules: published number structures, Registrar of Companies state codes, CIN company type codes. | Rules implemented in this repo (MIT). |
| IFSC | [Razorpay IFSC API](https://github.com/razorpay/ifsc), built from RBI NEFT/RTGS lists and NPCI lists; or its `IFSC.csv` release file when `INDIA_IFSC_CSV` is set. | razorpay/ifsc says its code is MIT and "the dataset itself is under public domain". The hosted API is free with no published SLA or rate limit; self-host it for production. |
| PIN codes (default) | [PostalPinCode API](http://www.postalpincode.in/Api-Details), a free community API over India Post data. | No published licence or SLA. Fine for demos; use the CSV option for production. |
| PIN codes (offline) | "All India Pincode Directory" from [data.gov.in](https://data.gov.in). | Government Open Data License - India. |

## Limits

- **No GST registration lookup.** `validate_gstin` proves a GSTIN is well formed, not that it is registered, active, or belongs to a given business name. That needs the GST portal or a licensed GST Suvidha Provider (GSP) API, which are not free and open.
- **No PAN lookup.** PAN checks are format-only.
- **CIN, TAN and Udyam checks are structure-only.** These numbers have no check digit, so a typo that keeps the structure (one digit changed) is not caught, and nothing confirms the company or enterprise exists. A CIN state or company type code missing from this server's list gives a warning, not an error.
- A company registered in one state can hold GSTINs and offices in others, so a CIN state that differs from the GSTIN or PIN code state is a warning, not an issue.
- IFSC data is only as fresh as Razorpay's dataset; recently merged or closed branches may lag. With a local `IFSC.csv`, it is only as fresh as your copy: download a new one now and then.
- The PostalPinCode API is run by a third party and can be slow or down. The tools then say so instead of guessing.
- Special GST registrations (TDS/TCS deductors, UN bodies, non-resident taxpayers) use slightly different formats; they are checked for the check digit and flagged with a warning rather than rejected.
- State names differ between sources ("TAMIL NADU", "Tamilnadu", "Orissa"/"Odisha"); the cross-check normalises common spellings, but an unusual spelling could cause a false mismatch.

## Development

```bash
uv run pytest            # offline tests, including end-to-end MCP client tests (fake HTTP)
uv run pytest -m live    # real calls to the public APIs (also run weekly by GitHub Actions)
```

### Releasing

1. Raise the version in `pyproject.toml`, `src/india_business_mcp/__init__.py`, `server.json` (both places) and `mcpb/manifest.json`. A test fails if they differ.
2. Merge to `main`, then publish a GitHub release with tag `vX.Y.Z`.
3. The `publish` workflow runs the tests, uploads to PyPI, builds the Claude Desktop extension and attaches it to the release, then lists the version (PyPI package and extension) in the [MCP Registry](https://registry.modelcontextprotocol.io).

To build the extension locally: `./scripts/build_mcpb.sh` (needs Node.js); the file lands in `dist/`.

Layout:

```
src/india_business_mcp/
  server.py    MCP tools and resources
  gst.py       GSTIN / PAN validation (offline)
  registrations.py  CIN / TAN / Udyam validation (offline)
  banks.py     IFSC format + common bank codes (offline)
  sources.py   HTTP lookups, cache, local IFSC / PIN code files
  states.py    GST state codes, postal zones, state-name matching
mcpb/          Claude Desktop extension manifest and entry point
server.json    MCP Registry listing
tests/         unit + end-to-end tests
scripts/demo.py, scripts/build_mcpb.sh
```

Built with the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) (v2, `MCPServer`).

## Built by Kriskav: custom MCP servers

This server is a demo from **Kriskav**. We build custom MCP servers that connect your product, API or business data (Tally, Zoho, in-house databases) to Claude and other AI assistants.

## License

MIT. See [LICENSE](LICENSE).
