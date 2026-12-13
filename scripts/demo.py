"""Start the server over stdio (the way Claude Desktop does) and call every tool once.

    python scripts/demo.py            # uses the installed `india-business-mcp` command
    python scripts/demo.py --offline  # only the offline tools

Live tools need internet access to ifsc.razorpay.com and api.postalpincode.in.
"""

from __future__ import annotations

import asyncio
import json
import sys

from mcp import Client, StdioServerParameters

CALLS = [
    ("validate_gstin", {"gstin": "27AAPFU0939F1ZV"}),
    ("validate_gstin", {"gstin": "27AAPFU0939F1ZW"}),
    ("validate_pan", {"pan": "AAPFU0939F"}),
    ("validate_cin", {"cin": "L17110MH1973PLC019786"}),
    ("validate_tan", {"tan": "MUMA12345B"}),
    ("validate_udyam", {"udyam": "UDYAM-MH-26-0012345"}),
    ("lookup_ifsc", {"ifsc": "HDFC0000001"}),
    ("lookup_pincode", {"pincode": "600004"}),
    ("find_post_office", {"name": "Mylapore", "limit": 3}),
    ("verify_business_details", {"gstin": "29AAGCB7383J1Z4", "ifsc": "HDFC0000001", "pincode": "600004"}),
]
OFFLINE = {"validate_gstin", "validate_pan", "validate_cin", "validate_tan", "validate_udyam"}


async def main(offline: bool) -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "india_business_mcp"])
    async with Client(params) as client:
        tools = await client.list_tools()
        print("Tools:", ", ".join(t.name for t in tools.tools))
        for name, args in CALLS:
            if offline and name not in OFFLINE:
                continue
            res = await client.call_tool(name, args)
            body = res.structured_content if res.structured_content is not None else res.content[0].text
            print(f"\n=== {name}({json.dumps(args)})  error={res.is_error}")
            print(json.dumps(body, indent=2, ensure_ascii=False)[:1500] if not isinstance(body, str) else body)


if __name__ == "__main__":
    asyncio.run(main("--offline" in sys.argv))
