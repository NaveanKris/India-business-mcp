"""Entry point for the Claude Desktop extension (.mcpb).

The host runs this with uv inside the unpacked extension, where pyproject.toml makes
the india_business_mcp package and its dependencies available.
"""

from india_business_mcp.server import main

main()
