FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir .

RUN useradd --create-home --uid 10001 mcp
USER mcp

# stdio by default (for Claude Desktop / Claude Code). For HTTP:
#   docker run -p 8000:8000 india-business-mcp --transport streamable-http --host 0.0.0.0
ENTRYPOINT ["india-business-mcp"]
