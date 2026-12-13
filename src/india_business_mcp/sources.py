"""Live lookups against free public sources, with a small in-memory cache.

* IFSC   -> https://ifsc.razorpay.com/<IFSC>            (Razorpay, data in the public domain)
         or a local copy of Razorpay's IFSC.csv release file, if INDIA_IFSC_CSV is set.
* PIN    -> https://api.postalpincode.in/pincode/<PIN>  (free community API over India Post data)
           or a local copy of the government "All India Pincode Directory" CSV
           (data.gov.in, Government Open Data License - India), if INDIA_PINCODE_CSV is set.

Base URLs can be overridden with IFSC_API_BASE and PINCODE_API_BASE (e.g. to point at a
self-hosted copy of razorpay/ifsc-api).
"""

from __future__ import annotations

import csv
import os
import sys
import time
from urllib.parse import quote
from dataclasses import dataclass, field
from typing import Any

import httpx

from . import __version__
from .banks import COMMON_BANK_CODES

USER_AGENT = f"india-business-mcp/{__version__}"
DEFAULT_IFSC_BASE = "https://ifsc.razorpay.com"
DEFAULT_PINCODE_BASE = "https://api.postalpincode.in"


IFSC_API_SOURCE = "ifsc.razorpay.com"
IFSC_CSV_SOURCE = "local IFSC.csv (Razorpay dataset)"


def _branch_record(data: dict[str, Any], code: str, source: str) -> dict[str, Any]:
    """Branch fields in the shape the tools return, from a Razorpay API answer or CSV row."""
    bank_code = _clean(data.get("BANKCODE")) or code[:4]
    return {
        "ifsc": _clean(data.get("IFSC")) or code,
        "bank": _clean(data.get("BANK")) or COMMON_BANK_CODES.get(bank_code),
        "bank_code": bank_code,
        "branch": _clean(data.get("BRANCH")),
        "address": _clean(data.get("ADDRESS")),
        "city": _clean(data.get("CITY")),
        "centre": _clean(data.get("CENTRE")),
        "district": _clean(data.get("DISTRICT")),
        "state": _clean(data.get("STATE")),
        "contact": _clean(data.get("CONTACT")),
        "micr": _clean(data.get("MICR")),
        "swift": _clean(data.get("SWIFT")),
        "payment_systems": {
            "neft": _yes(data.get("NEFT")),
            "rtgs": _yes(data.get("RTGS")),
            "imps": _yes(data.get("IMPS")),
            "upi": _yes(data.get("UPI")),
        },
        "source": source,
    }


class IfscTable:
    """Razorpay's IFSC.csv release file, indexed by IFSC.

    The file has about 180,000 rows (35 MB). Only the byte offset of each row is kept in
    memory; a row is read from disk when it is looked up.
    """

    def __init__(self, path: str) -> None:
        self.path = path
        self._offsets: dict[str, int] = {}
        with open(path, "rb") as fh:
            header_line = fh.readline()
            self.columns = next(csv.reader([header_line.decode("utf-8-sig")]))
            if "IFSC" not in self.columns:
                raise ValueError(f"{path}: no 'IFSC' column found; expected Razorpay's IFSC.csv")
            col = self.columns.index("IFSC")
            offset = fh.tell()
            for line in fh:
                if line.count(b'"') % 2:
                    raise ValueError(f"{path}: a row spans several lines; expected Razorpay's IFSC.csv")
                text = line.decode("utf-8").rstrip("\r\n")
                if text:
                    row = next(csv.reader([text]))
                    if len(row) > col and row[col]:
                        self._offsets[row[col].strip().upper()] = offset
                offset += len(line)

    def __len__(self) -> int:
        return len(self._offsets)

    def get(self, code: str) -> dict[str, Any] | None:
        offset = self._offsets.get(code)
        if offset is None:
            return None
        with open(self.path, "rb") as fh:
            fh.seek(offset)
            row = next(csv.reader([fh.readline().decode("utf-8").rstrip("\r\n")]))
        data = {k: (None if v.strip() in {"", "NA"} else v) for k, v in zip(self.columns, row)}
        return _branch_record(data, code, IFSC_CSV_SOURCE)


class SourceUnavailable(Exception):
    """The upstream service could not be reached or answered with an error."""


@dataclass
class _Cache:
    ttl_seconds: float = 6 * 3600
    max_items: int = 2048
    _items: dict[str, tuple[float, Any]] = field(default_factory=dict)

    def get(self, key: str) -> Any | None:
        hit = self._items.get(key)
        if hit is None:
            return None
        stored_at, value = hit
        if time.monotonic() - stored_at > self.ttl_seconds:
            self._items.pop(key, None)
            return None
        return value

    def put(self, key: str, value: Any) -> None:
        if len(self._items) >= self.max_items:
            self._items.pop(next(iter(self._items)))
        self._items[key] = (time.monotonic(), value)


def _yes(v: Any) -> bool | None:
    if isinstance(v, bool):
        return v
    if v is None:
        return None
    return str(v).strip().lower() in {"true", "yes", "1", "y"}


def _clean(v: Any) -> Any:
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


class Sources:
    """Holds the HTTP client, cache and optional offline pincode table."""

    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        *,
        ifsc_base: str | None = None,
        pincode_base: str | None = None,
        pincode_csv: str | None = None,
        ifsc_csv: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        self._client = client
        self._timeout = timeout
        self.ifsc_base = (ifsc_base or os.environ.get("IFSC_API_BASE") or DEFAULT_IFSC_BASE).rstrip("/")
        self.pincode_base = (pincode_base or os.environ.get("PINCODE_API_BASE") or DEFAULT_PINCODE_BASE).rstrip("/")
        self.cache = _Cache()
        self.load_warnings: list[str] = []
        self.pincode_table: dict[str, list[dict[str, Any]]] | None = self._load(
            pincode_csv, "INDIA_PINCODE_CSV", load_pincode_csv, "PIN code"
        )
        self.ifsc_table: IfscTable | None = self._load(ifsc_csv, "INDIA_IFSC_CSV", IfscTable, "IFSC")

    def _load(self, given: str | None, env_name: str, loader: Any, what: str) -> Any:
        """Load an optional local data file. A missing or unreadable file is reported and
        the online source is used instead, so a wrong setting never stops the server."""
        path = given if given is not None else os.environ.get(env_name, "")
        path = path.strip()
        # Claude Desktop extensions pass "${user_config.x}" through when an optional file is not chosen.
        if not path or path.startswith("${"):
            return None
        try:
            return loader(path)
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            msg = f"{env_name}: could not load {path!r} ({exc}). Using the online {what} service instead."
            self.load_warnings.append(msg)
            print(f"india-business-mcp: {msg}", file=sys.stderr)
            return None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self._timeout,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                follow_redirects=True,
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()

    async def _get_json(self, url: str, service: str) -> tuple[int, Any]:
        try:
            resp = await self.client.get(url)
        except httpx.TimeoutException as exc:
            raise SourceUnavailable(f"{service} did not answer in time.") from exc
        except httpx.HTTPError as exc:
            raise SourceUnavailable(f"Could not reach {service} (network error: {exc.__class__.__name__}).") from exc
        if resp.status_code == 404:
            return 404, None
        if resp.status_code >= 400:
            raise SourceUnavailable(f"{service} answered HTTP {resp.status_code}.")
        try:
            return resp.status_code, resp.json()
        except ValueError as exc:
            raise SourceUnavailable(f"{service} returned something that is not JSON.") from exc

    # ---- IFSC -----------------------------------------------------------------
    async def ifsc(self, code: str) -> dict[str, Any] | None:
        """Branch details for a well-formed IFSC, or None if the code does not exist."""
        if self.ifsc_table is not None:
            return self.ifsc_table.get(code)
        key = f"ifsc:{code}"
        cached = self.cache.get(key)
        if cached is not None:
            return cached or None
        status, data = await self._get_json(f"{self.ifsc_base}/{code}", "the IFSC service (Razorpay)")
        if status == 404 or not isinstance(data, dict):
            self.cache.put(key, {})
            return None
        branch = _branch_record(data, code, IFSC_API_SOURCE)
        self.cache.put(key, branch)
        return branch


    # ---- PIN codes --------------------------------------------------------------
    async def pincode(self, pin: str) -> tuple[list[dict[str, Any]], str]:
        """Post offices for a PIN code, and the name of the source used."""
        if self.pincode_table is not None:
            return self.pincode_table.get(pin, []), "local pincode directory CSV"
        key = f"pin:{pin}"
        cached = self.cache.get(key)
        if cached is not None:
            return cached, "api.postalpincode.in"
        _, data = await self._get_json(f"{self.pincode_base}/pincode/{pin}", "the PIN code service")
        offices = _parse_postal_api(data)
        self.cache.put(key, offices)
        return offices, "api.postalpincode.in"

    async def post_offices_by_name(self, name: str) -> tuple[list[dict[str, Any]], str]:
        needle = name.strip().lower()
        if self.pincode_table is not None:
            hits = [
                o
                for offices in self.pincode_table.values()
                for o in offices
                if needle in (o.get("name") or "").lower()
            ]
            return hits, "local pincode directory CSV"
        key = f"po:{needle}"
        cached = self.cache.get(key)
        if cached is not None:
            return cached, "api.postalpincode.in"
        url = f"{self.pincode_base}/postoffice/{quote(name.strip(), safe='')}"
        _, data = await self._get_json(url, "the PIN code service")
        offices = _parse_postal_api(data)
        self.cache.put(key, offices)
        return offices, "api.postalpincode.in"


def _office(o: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": _clean(o.get("Name")),
        "pincode": _clean(str(o.get("Pincode"))) if o.get("Pincode") is not None else None,
        "branch_type": _clean(o.get("BranchType")),
        "delivery": _clean(o.get("DeliveryStatus")),
        "block": _clean(o.get("Block")),
        "district": _clean(o.get("District")),
        "division": _clean(o.get("Division")),
        "region": _clean(o.get("Region")),
        "circle": _clean(o.get("Circle")),
        "state": _clean(o.get("State")),
    }


def _parse_postal_api(data: Any) -> list[dict[str, Any]]:
    """The API returns a one-element list: [{"Status": "Success"|"Error"|"404", "PostOffice": [...]|null}]."""
    if data is None:
        return []
    if isinstance(data, list):
        data = data[0] if data else {}
    if not isinstance(data, dict):
        raise SourceUnavailable("The PIN code service returned an unexpected shape.")
    status = str(data.get("Status", "")).lower()
    offices = data.get("PostOffice") or []
    if status != "success":
        return []
    return [_office(o) for o in offices if isinstance(o, dict)]


# Column names used by data.gov.in's "All India Pincode Directory" (matched case-insensitively).
_CSV_COLUMNS = {
    "name": ("officename", "office_name", "name"),
    "pincode": ("pincode", "pin"),
    "branch_type": ("officetype", "office_type", "branchtype"),
    "delivery": ("delivery", "deliverystatus"),
    "district": ("district", "districtname"),
    "division": ("divisionname", "division"),
    "region": ("regionname", "region"),
    "circle": ("circlename", "circle"),
    "state": ("statename", "state"),
}


def load_pincode_csv(path: str) -> dict[str, list[dict[str, Any]]]:
    table: dict[str, list[dict[str, Any]]] = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        lower = {c.lower().strip(): c for c in (reader.fieldnames or [])}
        mapping = {
            out: next((lower[c] for c in cands if c in lower), None) for out, cands in _CSV_COLUMNS.items()
        }
        if mapping["pincode"] is None:
            raise ValueError(f"{path}: no 'pincode' column found")
        for row in reader:
            rec = {out: _clean(row.get(col)) if col else None for out, col in mapping.items()}
            pin = (rec["pincode"] or "").strip()
            if pin:
                rec["pincode"] = pin
                rec["block"] = None
                table.setdefault(pin, []).append(rec)
    return table
