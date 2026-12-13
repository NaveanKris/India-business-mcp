"""Real-network smoke tests. Run with:  pytest -m live"""

import pytest

from india_business_mcp.sources import Sources

pytestmark = pytest.mark.live


async def test_live_ifsc():
    s = Sources(pincode_csv="", ifsc_csv="")
    r = await s.ifsc("HDFC0000001")
    assert r and r["bank"]
    assert await s.ifsc("HDFC0999999") is None
    await s.aclose()


async def test_live_pincode():
    s = Sources(pincode_csv="", ifsc_csv="")
    offices, _ = await s.pincode("600004")
    assert offices and offices[0]["state"]
    await s.aclose()
