"""Shared fixtures: a Sources object whose HTTP calls are answered by a fake transport.

The fake payloads copy the field layout that the real services return, so the parsing
code is exercised without network access. Run `pytest -m live` to hit the real APIs.
"""

from __future__ import annotations

import httpx
import pytest

from india_business_mcp.sources import Sources

IFSC_OK = {
    "BANK": "HDFC Bank",
    "IFSC": "HDFC0000001",
    "BRANCH": "SANDOZ HOUSE",
    "ADDRESS": "SANDOZ HOUSE, SHIVSAGAR ESTATE, DR ANNIE BESANT ROAD, WORLI, MUMBAI 400018",
    "CONTACT": "",
    "CITY": "MUMBAI",
    "CENTRE": "MUMBAI",
    "DISTRICT": "MUMBAI",
    "STATE": "MAHARASHTRA",
    "MICR": "400240002",
    "SWIFT": "HDFCINBB",
    "BANKCODE": "HDFC",
    "UPI": True,
    "RTGS": True,
    "NEFT": True,
    "IMPS": True,
}

PIN_OK = [
    {
        "Message": "Number of pincode(s) found:2",
        "Status": "Success",
        "PostOffice": [
            {"Name": "Mylapore", "Description": None, "BranchType": "Head Post Office", "DeliveryStatus": "Delivery",
             "Circle": "Tamilnadu", "District": "Chennai", "Division": "Chennai City Central", "Region": "Chennai City",
             "Block": "Mylapore", "State": "Tamil Nadu", "Country": "India", "Pincode": "600004"},
            {"Name": "Mandaveli", "Description": None, "BranchType": "Sub Post Office", "DeliveryStatus": "Non-Delivery",
             "Circle": "Tamilnadu", "District": "Chennai", "Division": "Chennai City Central", "Region": "Chennai City",
             "Block": "Mylapore", "State": "Tamil Nadu", "Country": "India", "Pincode": "600004"},
        ],
    }
]

PIN_NONE = [{"Message": "No records found", "Status": "Error", "PostOffice": None}]


def make_handler(calls: list[str], *, fail: bool = False):
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if fail:
            raise httpx.ConnectError("boom", request=request)
        path = request.url.path
        if request.url.host == "ifsc.test":
            if path == "/HDFC0000001":
                return httpx.Response(200, json=IFSC_OK)
            if path == "/SBIN0999999":
                return httpx.Response(500, text="oops")
            return httpx.Response(404, json="Not Found")
        if request.url.host == "pin.test":
            if path == "/pincode/600004":
                return httpx.Response(200, json=PIN_OK)
            if path.startswith("/postoffice/"):
                return httpx.Response(200, json=PIN_OK)
            return httpx.Response(200, json=PIN_NONE)
        return httpx.Response(404)

    return handler


@pytest.fixture
def calls() -> list[str]:
    return []


@pytest.fixture
def sources(calls) -> Sources:
    client = httpx.AsyncClient(transport=httpx.MockTransport(make_handler(calls)))
    return Sources(client, ifsc_base="https://ifsc.test", pincode_base="https://pin.test", pincode_csv="", ifsc_csv="")


@pytest.fixture
def offline_sources(calls) -> Sources:
    client = httpx.AsyncClient(transport=httpx.MockTransport(make_handler(calls, fail=True)))
    return Sources(client, ifsc_base="https://ifsc.test", pincode_base="https://pin.test", pincode_csv="", ifsc_csv="")
