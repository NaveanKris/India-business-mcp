"""End-to-end: talk to the server through a real MCP client, in-process."""

import json

import pytest
from mcp import Client

from india_business_mcp.server import create_server


def data(result):
    assert not result.is_error, result.content
    if result.structured_content is not None:
        sc = result.structured_content
        return sc.get("result", sc) if isinstance(sc, dict) and set(sc) == {"result"} else sc
    return json.loads(result.content[0].text)


# Each test opens its own client: an async-generator fixture would enter and exit the
# client's task group in different tasks, which anyio does not allow.


async def test_lists_tools_and_resources(sources):
    async with Client(create_server(sources)) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        assert names == {"validate_gstin", "validate_pan", "lookup_ifsc", "lookup_pincode", "find_post_office", "verify_business_details"}
        uris = {str(r.uri) for r in (await client.list_resources()).resources}
        assert uris == {"india://gst/state-codes", "india://postal/zones"}


async def test_read_resources(sources):
    async with Client(create_server(sources)) as client:
        codes = json.loads((await client.read_resource("india://gst/state-codes")).contents[0].text)
        assert codes["27"] == "Maharashtra" and codes["33"] == "Tamil Nadu" and len(codes) == 41
        zones = json.loads((await client.read_resource("india://postal/zones")).contents[0].text)
        assert set(zones) == set("123456789") and zones["6"].startswith("Southern")


async def test_validate_gstin_tool(sources):
    async with Client(create_server(sources)) as client:
        r = data(await client.call_tool("validate_gstin", {"gstin": "27AAPFU0939F1ZV"}))
        assert r["valid_format"] and r["state"] == "Maharashtra"


async def test_lookup_ifsc_tool(sources):
    async with Client(create_server(sources)) as client:
        r = data(await client.call_tool("lookup_ifsc", {"ifsc": "hdfc0000001"}))
        assert r["found"] and r["bank"] == "HDFC Bank" and r["micr"] == "400240002"
        bad = data(await client.call_tool("lookup_ifsc", {"ifsc": "HDFC1000001"}))
        assert bad["found"] is False and bad["valid_format"] is False
        missing = data(await client.call_tool("lookup_ifsc", {"ifsc": "HDFC0999999"}))
        assert missing["found"] is False and missing["valid_format"] is True


async def test_lookup_ifsc_upstream_error_is_a_tool_error(sources):
    async with Client(create_server(sources)) as client:
        res = await client.call_tool("lookup_ifsc", {"ifsc": "SBIN0999999"})
        assert res.is_error
        assert "State Bank of India" in res.content[0].text


async def test_lookup_pincode_tool(sources):
    async with Client(create_server(sources)) as client:
        r = data(await client.call_tool("lookup_pincode", {"pincode": "600004"}))
        assert r["found"] and r["state"] == "Tamil Nadu" and r["post_office_count"] == 2
        assert r["postal_zone"].startswith("Southern")


async def test_find_post_office(sources):
    async with Client(create_server(sources)) as client:
        r = data(await client.call_tool("find_post_office", {"name": "Mylapore", "limit": 1}))
        assert r["total"] == 2 and len(r["results"]) == 1


async def test_input_validation_rejects_bad_args(sources):
    async with Client(create_server(sources)) as client:
        res = await client.call_tool("find_post_office", {"name": "ab"})
        assert res.is_error


async def test_verify_flags_state_mismatch(sources):
    async with Client(create_server(sources)) as client:
        # Karnataka GSTIN with a Chennai PIN code.
        r = data(await client.call_tool("verify_business_details", {"gstin": "29AAGCB7383J1Z4", "pincode": "600004", "ifsc": "HDFC0000001"}))
        s = r["summary"]
        assert not s["ok"]
        assert any("Karnataka" in i and "Tamil Nadu" in i for i in s["issues"])
        assert any("Bank branch" in w for w in s["warnings"])


async def test_verify_pan_mismatch_and_happy_path(sources):
    async with Client(create_server(sources)) as client:
        r = data(await client.call_tool("verify_business_details", {"gstin": "27AAPFU0939F1ZV", "pan": "AAPFU0939F"}))
        assert r["summary"]["ok"] and r["summary"]["all_checks_ran"]
        r = data(await client.call_tool("verify_business_details", {"gstin": "27AAPFU0939F1ZV", "pan": "AAPFU0939G"}))
        assert any("does not match" in i for i in r["summary"]["issues"])


async def test_verify_needs_input(sources):
    async with Client(create_server(sources)) as client:
        assert (await client.call_tool("verify_business_details", {})).is_error


async def test_offline_degrades_gracefully(offline_sources):
    async with Client(create_server(offline_sources)) as c:
        r = data(await c.call_tool("verify_business_details", {"gstin": "33ABCDE1234F1ZX", "ifsc": "HDFC0000001"}))
        assert any("IFSC not checked live" in w for w in r["summary"]["warnings"])
        assert r["summary"]["all_checks_ran"] is False


async def test_offline_flags_state_mismatch_from_pin_zone(offline_sources):
    async with Client(create_server(offline_sources)) as c:
        # Karnataka GSTIN, Chennai PIN code (zone 6), PIN service down.
        r = data(await c.call_tool("verify_business_details", {"gstin": "29AAGCB7383J1Z4", "pincode": "600004"}))
        s = r["summary"]
        assert not s["ok"] and s["all_checks_ran"] is False
        assert any("Karnataka" in i and "postal zone" in i for i in s["issues"])
        assert r["pincode"]["postal_zone"].startswith("Southern")


async def test_offline_pin_zone_match_is_not_flagged(offline_sources):
    async with Client(create_server(offline_sources)) as c:
        # Tamil Nadu GSTIN, Chennai PIN code: same zone, nothing to flag.
        r = data(await c.call_tool("verify_business_details", {"gstin": "33AAGCB7383J1ZF", "pincode": "600004"}))
        assert r["summary"]["issues"] == [] and r["summary"]["ok"]
