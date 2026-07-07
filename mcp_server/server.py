"""Single MCP server exposing internal APIs as tools, generated from OpenAPI specs.

To point at the real service instead of the local mock:
    API_BASE_URL=https://your-service.internal uv run python mcp_server/server.py

Adding a second backend later = fetch its spec, build another FastMCP.from_openapi(),
and mount it here: mcp.mount(other_server, prefix="other").
"""

import os

import httpx
from fastmcp import FastMCP
from fastmcp.server.providers.openapi import MCPType, RouteMap

BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

spec = httpx.get(f"{BASE_URL}/openapi.json").json()
client = httpx.AsyncClient(base_url=BASE_URL)
# When the real service needs auth: httpx.AsyncClient(base_url=..., headers={"Authorization": f"Bearer {token}"})

mcp = FastMCP.from_openapi(
    openapi_spec=spec,
    client=client,
    name="internal-tools",
    route_maps=[
        RouteMap(pattern=r"^/admin/.*", mcp_type=MCPType.EXCLUDE),
        RouteMap(tags={"internal"}, mcp_type=MCPType.EXCLUDE),
        # everything not excluded above becomes a TOOL by default
    ],
)

if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8001)
