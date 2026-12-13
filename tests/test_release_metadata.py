"""Release metadata must agree, or the PyPI upload or the MCP Registry listing breaks."""

import json
import re
from pathlib import Path

from india_business_mcp import __version__

ROOT = Path(__file__).resolve().parent.parent


def pyproject_version() -> str:
    m = re.search(r'^version\s*=\s*"([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M)
    assert m
    return m.group(1)


def test_versions_match():
    server = json.loads((ROOT / "server.json").read_text())
    manifest = json.loads((ROOT / "mcpb" / "manifest.json").read_text())
    versions = {pyproject_version(), __version__, server["version"], manifest["version"], *(p["version"] for p in server["packages"])}
    assert len(versions) == 1, f"Versions differ: {versions}"


def test_readme_has_registry_name():
    # The MCP Registry checks for this line in the PyPI description (the README).
    name = json.loads((ROOT / "server.json").read_text())["name"]
    assert re.search(rf"mcp-name: {re.escape(name)}(\s|-->)", (ROOT / "README.md").read_text())


def test_server_json_points_at_this_package():
    server = json.loads((ROOT / "server.json").read_text())
    assert server["packages"][0]["identifier"] == "india-business-mcp"
    assert len(server["description"]) <= 100


async def test_extension_manifest_lists_every_tool():
    from mcp import Client

    from india_business_mcp.server import create_server
    from india_business_mcp.sources import Sources

    manifest = json.loads((ROOT / "mcpb" / "manifest.json").read_text())
    async with Client(create_server(Sources(pincode_csv="", ifsc_csv=""))) as c:
        tools = {t.name for t in (await c.list_tools()).tools}
    assert {t["name"] for t in manifest["tools"]} == tools
