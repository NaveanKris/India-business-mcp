#!/usr/bin/env bash
# Build the Claude Desktop extension: dist/india-business-mcp-<version>.mcpb
# Needs Node.js (for npx) and is run from the repository root.
set -euo pipefail

version=$(python3 -c "import json; print(json.load(open('mcpb/manifest.json'))['version'])")
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

cp mcpb/manifest.json mcpb/main.py mcpb/.mcpbignore "$stage/"
cp pyproject.toml uv.lock README.md LICENSE "$stage/"
mkdir -p "$stage/src"
cp -r src/india_business_mcp "$stage/src/"
find "$stage" -name __pycache__ -type d -prune -exec rm -rf {} +

mkdir -p dist
npx --yes @anthropic-ai/mcpb@2 validate "$stage/manifest.json"
npx --yes @anthropic-ai/mcpb@2 pack "$stage" "dist/india-business-mcp-$version.mcpb"
echo "Built dist/india-business-mcp-$version.mcpb"
