"""Is an MCP server answering? A handshake and a tool list, for the deep health check.

Not ``ping``: not every server implements it, and a server without tools is no use to us anyway.
"""

from __future__ import annotations

import asyncio

from fastmcp import Client

TIMEOUT_SECONDS = 2.0


def mcp_up(url: str) -> bool:
    async def ping() -> bool:
        async with Client(url, timeout=TIMEOUT_SECONDS) as client:
            return bool(await client.list_tools())

    try:
        return bool(asyncio.run(asyncio.wait_for(ping(), TIMEOUT_SECONDS + 1)))
    except Exception:  # noqa: BLE001 - any failure means the server is not usable
        return False
