"""The MCP server: tool definitions and wiring."""

from __future__ import annotations

import argparse
import json
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import __version__
from .banks import check_ifsc_format
from .gst import validate_gstin as _validate_gstin
from .gst import validate_pan as _validate_pan
from .registrations import validate_cin as _validate_cin
from .registrations import validate_tan as _validate_tan
from .registrations import validate_udyam as _validate_udyam
from .sources import Sources, SourceUnavailable
from .states import GST_STATE_CODES, POSTAL_ZONES, state_in_postal_zone, state_key

INSTRUCTIONS = """\
Checks for Indian business identifiers.

- validate_gstin / validate_pan / validate_cin / validate_tan / validate_udyam run offline
  and check format (and the GSTIN check digit) only. They do NOT prove a number is
  registered or active.
- lookup_ifsc and lookup_pincode / find_post_office call free public sources
  and return branch or post office details.
- verify_business_details runs several checks at once and cross-checks the states
  (e.g. a GSTIN registered in Tamil Nadu with a Karnataka address is flagged).
Report the limits above to the user when they matter."""

OFFLINE = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)
ONLINE = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=True)

GstinArg = Annotated[str, Field(description="15-character GSTIN, e.g. 27AAPFU0939F1ZV. Spaces and dashes are ignored.", max_length=40)]
PanArg = Annotated[str, Field(description="10-character PAN, e.g. ABCDE1234F.", max_length=30)]
IfscArg = Annotated[str, Field(description="11-character IFSC, e.g. HDFC0000001.", max_length=30)]
PinArg = Annotated[str, Field(description="6-digit Indian PIN code, e.g. 600001.", max_length=20)]
CinArg = Annotated[str, Field(description="21-character Corporate Identity Number, e.g. L17110MH1973PLC019786.", max_length=40)]
TanArg = Annotated[str, Field(description="10-character TAN, e.g. MUMA12345B.", max_length=30)]
UdyamArg = Annotated[str, Field(description="Udyam Registration Number, e.g. UDYAM-MH-26-0012345.", max_length=40)]


def check_pincode_format(pincode: str) -> dict[str, Any]:
    value = "".join(ch for ch in (pincode or "") if not ch.isspace())
    errors: list[str] = []
    if not (len(value) == 6 and value.isdigit()):
        errors.append("PIN code must be exactly 6 digits.")
    elif value[0] == "0":
        errors.append("PIN codes never start with 0.")
    zone = POSTAL_ZONES.get(value[0]) if not errors else None
    return {"input": pincode, "pincode": value, "valid_format": not errors, "postal_zone": zone, "errors": errors}


def create_server(sources: Sources | None = None) -> MCPServer:
    src = sources or Sources()
    mcp = MCPServer(
        name="india-business-mcp",
        title="India Business Checks",
        version=__version__,
        instructions=INSTRUCTIONS,
    )

    # ---------------------------------------------------------------- GST / PAN
    @mcp.tool(title="Validate GSTIN", annotations=OFFLINE)
    def validate_gstin(gstin: GstinArg) -> dict[str, Any]:
        """Check that a GSTIN is well formed: length, state code, embedded PAN and check digit.

        Works offline. Returns the state, the PAN and its holder type (company, firm,
        individual...). It does not confirm the GSTIN is registered or active.
        """
        return _validate_gstin(gstin)

    @mcp.tool(title="Validate PAN", annotations=OFFLINE)
    def validate_pan(pan: PanArg) -> dict[str, Any]:
        """Check that a PAN is well formed and say what type of holder it belongs to.

        Works offline. It does not confirm the PAN exists.
        """
        return _validate_pan(pan)

    # ------------------------------------------------------ company registrations
    @mcp.tool(title="Validate CIN", annotations=OFFLINE)
    def validate_cin(cin: CinArg) -> dict[str, Any]:
        """Check that a company's CIN (Corporate Identity Number) is well formed and decode it:
        listed or unlisted, industry code, state of registration, year of incorporation and
        company type (private, public, one person, government...).

        Works offline. It does not confirm the company exists or is active.
        """
        return _validate_cin(cin)

    @mcp.tool(title="Validate TAN", annotations=OFFLINE)
    def validate_tan(tan: TanArg) -> dict[str, Any]:
        """Check that a TAN (Tax Deduction and Collection Account Number) is well formed.

        Works offline. It does not confirm the TAN was issued.
        """
        return _validate_tan(tan)

    @mcp.tool(title="Validate Udyam number", annotations=OFFLINE)
    def validate_udyam(udyam: UdyamArg) -> dict[str, Any]:
        """Check that a Udyam (MSME) Registration Number is well formed, e.g. UDYAM-MH-26-0012345.

        Works offline. It does not confirm the enterprise is registered.
        """
        return _validate_udyam(udyam)

    def with_setup_warnings(result: dict[str, Any]) -> dict[str, Any]:
        # A local data file that failed to load is reported where its data would have been used.
        if src.load_warnings:
            result["setup_warnings"] = list(src.load_warnings)
        return result

    # ------------------------------------------------------------------- IFSC
    @mcp.tool(title="Look up IFSC", annotations=ONLINE)
    async def lookup_ifsc(ifsc: IfscArg) -> dict[str, Any]:
        """Look up a bank branch by IFSC: bank, branch, address, MICR, and which of
        NEFT, RTGS, IMPS and UPI it supports. Uses Razorpay's free IFSC API, or a local
        copy of Razorpay's IFSC dataset when one is configured.
        """
        fmt = check_ifsc_format(ifsc)
        if not fmt["valid_format"]:
            return {**fmt, "found": False}
        try:
            branch = await src.ifsc(fmt["ifsc"])
        except SourceUnavailable as exc:
            known = f" The format is valid and the code belongs to {fmt['bank_name_offline']}." if fmt["bank_name_offline"] else " The format is valid."
            raise ToolError(f"{exc}{known} Try again later.") from exc
        if branch is None:
            if src.ifsc_table is not None:
                msg = "This IFSC is not in the local IFSC file. It may be a typo or a closed branch, or newer than the file."
            else:
                msg = "No bank branch has this IFSC (it may be a typo or a closed branch)."
            return with_setup_warnings({**fmt, "found": False, "errors": [msg]})
        return with_setup_warnings({"input": ifsc, "ifsc": fmt["ifsc"], "valid_format": True, "found": True, **{k: v for k, v in branch.items() if k != "ifsc"}})

    # -------------------------------------------------------------- PIN codes
    @mcp.tool(title="Look up PIN code", annotations=ONLINE)
    async def lookup_pincode(pincode: PinArg) -> dict[str, Any]:
        """List the post offices for an Indian PIN code, with district, division and state."""
        fmt = check_pincode_format(pincode)
        if not fmt["valid_format"]:
            return {**fmt, "found": False}
        try:
            offices, source = await src.pincode(fmt["pincode"])
        except SourceUnavailable as exc:
            raise ToolError(f"{exc} The PIN code is well formed ({fmt['postal_zone']}). Try again later.") from exc
        if not offices:
            return with_setup_warnings({**fmt, "found": False, "source": source, "errors": ["No post office uses this PIN code."]})
        states = sorted({o["state"] for o in offices if o.get("state")})
        districts = sorted({o["district"] for o in offices if o.get("district")})
        return with_setup_warnings({**fmt, "found": True, "source": source, "state": states[0] if len(states) == 1 else states, "districts": districts, "post_office_count": len(offices), "post_offices": offices})

    @mcp.tool(title="Find post office", annotations=ONLINE)
    async def find_post_office(
        name: Annotated[str, Field(description="Post office or locality name, e.g. 'Mylapore'.", min_length=3, max_length=60)],
        limit: Annotated[int, Field(description="Maximum results to return.", ge=1, le=100)] = 20,
    ) -> dict[str, Any]:
        """Find post offices (and their PIN codes) by name."""
        try:
            offices, source = await src.post_offices_by_name(name)
        except SourceUnavailable as exc:
            raise ToolError(f"{exc} Try again later.") from exc
        return {"query": name, "source": source, "total": len(offices), "results": offices[:limit]}

    # ------------------------------------------------------------- combined check
    @mcp.tool(title="Verify business details", annotations=ONLINE)
    async def verify_business_details(
        gstin: Annotated[str | None, Field(description="GSTIN to validate.", max_length=40)] = None,
        pan: Annotated[str | None, Field(description="PAN to validate and match against the GSTIN.", max_length=30)] = None,
        ifsc: Annotated[str | None, Field(description="IFSC of the business bank account.", max_length=30)] = None,
        pincode: Annotated[str | None, Field(description="PIN code of the business address.", max_length=20)] = None,
        cin: Annotated[str | None, Field(description="Company CIN to validate.", max_length=40)] = None,
        tan: Annotated[str | None, Field(description="TAN to validate.", max_length=30)] = None,
        udyam: Annotated[str | None, Field(description="Udyam (MSME) Registration Number to validate.", max_length=40)] = None,
    ) -> dict[str, Any]:
        """Vendor/customer onboarding check: validate any of GSTIN, PAN, IFSC, PIN code, CIN,
        TAN and Udyam number together, then cross-check them (PAN inside the GSTIN, GSTIN state
        vs address state, company registration state, bank branch state). Returns per-item
        results plus a list of issues and warnings.
        """
        if not any([gstin, pan, ifsc, pincode, cin, tan, udyam]):
            raise ToolError("Give at least one of gstin, pan, ifsc, pincode, cin, tan or udyam.")
        out: dict[str, Any] = {}
        issues: list[str] = []
        warnings: list[str] = []
        states: dict[str, str] = {}

        if gstin:
            g = _validate_gstin(gstin)
            out["gstin"] = g
            issues += [f"GSTIN: {e}" for e in g["errors"]]
            if g.get("state") and g["valid_format"]:
                states["GSTIN"] = g["state"]
        if pan:
            p = _validate_pan(pan)
            out["pan"] = p
            issues += [f"PAN: {e}" for e in p["errors"]]
            if gstin and p["valid_format"] and out["gstin"].get("pan") and out["gstin"]["pan"] != p["pan"]:
                issues.append(f"PAN {p['pan']} does not match the PAN inside the GSTIN ({out['gstin']['pan']}).")
        if cin:
            c = _validate_cin(cin)
            out["cin"] = c
            issues += [f"CIN: {e}" for e in c["errors"]]
            if c["valid_format"] and c.get("state"):
                states["CIN (registered office)"] = c["state"]
        if tan:
            t = _validate_tan(tan)
            out["tan"] = t
            issues += [f"TAN: {e}" for e in t["errors"]]
        if udyam:
            u = _validate_udyam(udyam)
            out["udyam"] = u
            issues += [f"Udyam: {e}" for e in u["errors"]]
        if ifsc:
            try:
                r = await lookup_ifsc(ifsc)
                out["ifsc"] = r
                issues += [f"IFSC: {e}" for e in r.get("errors", [])]
                if r.get("found") and r.get("state"):
                    states["bank branch"] = r["state"]
            except ToolError as exc:
                out["ifsc"] = {"input": ifsc, "checked": False, "error": str(exc)}
                warnings.append(f"IFSC not checked live: {exc}")
        if pincode:
            try:
                r = await lookup_pincode(pincode)
                out["pincode"] = r
                issues += [f"PIN code: {e}" for e in r.get("errors", [])]
                if r.get("found") and isinstance(r.get("state"), str):
                    states["PIN code"] = r["state"]
            except ToolError as exc:
                fmt = check_pincode_format(pincode)
                out["pincode"] = {"input": pincode, "checked": False, "error": str(exc), "postal_zone": fmt["postal_zone"]}
                warnings.append(f"PIN code not checked live: {exc}")
                # Offline fallback: the first digit of a PIN code gives its postal zone.
                if "GSTIN" in states and state_in_postal_zone(states["GSTIN"], fmt["pincode"]) is False:
                    issues.append(
                        f"GSTIN is registered in {states['GSTIN']} but PIN code {fmt['pincode']} is in the "
                        f"{fmt['postal_zone']} postal zone, which does not include that state. "
                        "A GSTIN only covers one state (offline check from the first digit of the PIN code)."
                    )

        if "GSTIN" in states and "PIN code" in states and state_key(states["GSTIN"]) != state_key(states["PIN code"]):
            issues.append(f"GSTIN is registered in {states['GSTIN']} but the PIN code is in {states['PIN code']}. A GSTIN only covers one state.")
        cin_state = states.get("CIN (registered office)")
        if cin_state:
            elsewhere = [k for k in ("GSTIN", "PIN code") if k in states and state_key(states[k]) != state_key(cin_state)]
            if elsewhere:
                warnings.append(
                    f"The company is registered in {cin_state}, but the {' and '.join(elsewhere)} "
                    f"{'is' if len(elsewhere) == 1 else 'are'} in another state. Fine for a branch office; "
                    "worth checking if this should be the registered office."
                )
        if "bank branch" in states:
            others = {k: v for k, v in states.items() if k not in ("bank branch", "CIN (registered office)")}
            if others and all(state_key(v) != state_key(states["bank branch"]) for v in others.values()):
                warnings.append(f"Bank branch is in {states['bank branch']}, a different state. This is common and not an error by itself.")

        out["summary"] = {
            "ok": not issues,
            "all_checks_ran": not any(v.get("checked") is False for v in out.values() if isinstance(v, dict)),
            "issues": issues,
            "warnings": warnings,
            "states_seen": states,
            "note": "Format and directory checks only. GST registration status is not checked.",
        }
        return out

    # ---------------------------------------------------------------- resources
    @mcp.resource("india://gst/state-codes", name="gst_state_codes", title="GST state codes", mime_type="application/json")
    def gst_state_codes() -> str:
        """The two-digit state codes that start every GSTIN."""
        return json.dumps(GST_STATE_CODES, indent=2)

    @mcp.resource("india://postal/zones", name="postal_zones", title="PIN code zones", mime_type="application/json")
    def postal_zones() -> str:
        """What the first digit of a PIN code means."""
        return json.dumps(POSTAL_ZONES, indent=2)

    return mcp


def main() -> None:
    parser = argparse.ArgumentParser(prog="india-business-mcp", description=__doc__)
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = create_server()
    if args.transport == "stdio":
        server.run("stdio")
    else:
        server.run("streamable-http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
