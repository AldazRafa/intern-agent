"""MCP tools as LangChain tools, through FastMCP's own client.

``langchain-mcp-adapters`` 0.3.2 needs the MCP SDK below 2, FastMCP 4.2 needs 2.3 or newer, so
this small adapter replaces ``MultiServerMCPClient``. The clients are made once, at app start;
each call opens a short session on them.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastmcp import Client
from langchain_core.tools import StructuredTool

logger = logging.getLogger(__name__)


def mcp_tools(servers: dict[str, Any]) -> list[StructuredTool]:
    """One LangChain tool per MCP tool. A server that does not answer is skipped and logged."""
    tools: list[StructuredTool] = []
    for name, target in servers.items():
        client = Client(target)
        try:
            listed = asyncio.run(_list(client))
        except Exception as exc:  # noqa: BLE001 - any connection failure means: no tools from this server
            logger.warning("MCP server %s is not reachable: %s", name, type(exc).__name__)
            continue
        tools += [_tool(client, item) for item in listed]
    return tools


async def _list(client: Client):
    async with client:
        return await client.list_tools()


def _tool(client: Client, spec) -> StructuredTool:
    async def call(**kwargs: Any) -> str:
        async with client:
            result = await client.call_tool(spec.name, {k: v for k, v in kwargs.items() if v is not None}, raise_on_error=False)
        if result.is_error:
            return "Error: " + " ".join(getattr(block, "text", "") for block in result.content)
        data = result.data if result.data is not None else result.structured_content
        return json.dumps(data, ensure_ascii=False, default=str)

    def call_sync(**kwargs: Any) -> str:
        return asyncio.run(call(**kwargs))

    return StructuredTool(
        name=spec.name,
        description=spec.description or spec.name,
        args_schema=spec.input_schema,
        func=call_sync,
        coroutine=call,
    )
