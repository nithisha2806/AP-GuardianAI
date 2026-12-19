import json
import sys
import time
from typing import Any, Dict, List

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from backend.config import BASE_DIR
from backend.mcp_server import server as mcp_srv


class ERPMSPClient:
    """Calls the Official Python MCP SDK ERP server and records live tool traces."""

    def __init__(self) -> None:
        self.trace: List[Dict[str, Any]] = []

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any], prefer_stdio: bool = False) -> Dict[str, Any]:
        started = time.perf_counter()
        transport_used = "mcp_fastmcp_inprocess"
        result_data: Dict[str, Any] = {}

        if prefer_stdio:
            try:
                server_params = StdioServerParameters(
                    command=sys.executable,
                    args=["-m", "backend.mcp_server.server"],
                    cwd=str(BASE_DIR),
                )
                async with stdio_client(server_params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        res = await session.call_tool(tool_name, arguments=arguments)
                        raw_text = res.content[0].text if res.content else "{}"
                        result_data = json.loads(raw_text)
                        transport_used = "mcp_stdio_jsonrpc"
            except Exception:
                result_data = self._call_inprocess(tool_name, arguments)
        else:
            # Execute through FastMCP registered tool handler so every validation/RBAC/audit rule runs identically
            result_data = self._call_inprocess(tool_name, arguments)

        latency_ms = int((time.perf_counter() - started) * 1000)
        self.trace.append(
            {
                "tool": tool_name,
                "arguments": arguments,
                "transport": transport_used,
                "latency_ms": latency_ms,
                "status": "ERROR" if "error" in result_data else "OK",
                "result": result_data,
            }
        )
        return result_data

    def _call_inprocess(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        fn = getattr(mcp_srv, tool_name, None)
        if not fn:
            return {"error": f"Unknown MCP tool: {tool_name}"}
        try:
            raw = fn(**arguments)
            return json.loads(raw) if isinstance(raw, str) else raw
        except Exception as exc:
            return {"error": str(exc)}
