"""Thin wrapper over the official MCP ClientSession over stdio."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Any, AsyncIterator

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import PROJECT_ROOT


def _default_server_params() -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=str(PROJECT_ROOT),
        env=os.environ.copy(),
    )


def _parse_tool_result(result: Any) -> dict[str, Any]:
    """Extract JSON or text content from an MCP CallToolResult."""
    if getattr(result, "is_error", False) or getattr(result, "isError", False):
        texts = [
            getattr(item, "text", str(item))
            for item in getattr(result, "content", [])
        ]
        raise RuntimeError("MCP tool error: " + (" ".join(texts) or "Unknown error"))

    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        return structured

    texts: list[str] = []
    for item in getattr(result, "content", []):
        text = getattr(item, "text", None)
        if text is not None:
            texts.append(text)

    combined = "\n".join(texts).strip()
    if not combined:
        return {}
    try:
        parsed = json.loads(combined)
        return parsed if isinstance(parsed, dict) else {"result": parsed}
    except json.JSONDecodeError:
        return {"text": combined}


def _run_coro_sync(coro: Any) -> Any:
    """Run an async coroutine safely from synchronous code (even inside an event loop)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


class MCPHelpdeskClient:
    """Thin stdio ClientSession wrapper for calling hr-it-helpdesk-db MCP tools."""

    def __init__(self, server_params: StdioServerParameters | None = None) -> None:
        self.server_params = server_params or _default_server_params()

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[ClientSession]:
        """Open a live stdio MCP ClientSession and perform the MCP handshake."""
        async with stdio_client(self.server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session

    async def list_tools(self) -> list[dict[str, Any]]:
        """Discover available tools via the MCP tools/list protocol call."""
        async with self.connect() as session:
            response = await session.list_tools()
            return [
                {
                    "name": t.name,
                    "description": t.description or "",
                    "input_schema": getattr(t, "inputSchema", {}),
                }
                for t in response.tools
            ]

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Invoke a single tool via the MCP tools/call protocol call."""
        async with self.connect() as session:
            result = await session.call_tool(tool_name, arguments)
        return _parse_tool_result(result)

    def list_tools_sync(self) -> list[dict[str, Any]]:
        """Synchronous helper for list_tools()."""
        return _run_coro_sync(self.list_tools())

    def call_tool_sync(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Synchronous helper for call_tool()."""
        return _run_coro_sync(self.call_tool(tool_name, arguments))
