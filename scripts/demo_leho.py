"""Interim demo: the mock LEHO MCP server over Streamable HTTP.

Start the server first:   python mcp_servers/leho/server.py
Then, from the repo root: python scripts/demo_leho.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from fastmcp import Client

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.guardrails.input_guard import check_input

URL = "http://127.0.0.1:8102/mcp"


async def main() -> None:
    async with Client(URL) as c:
        tools = [t.name for t in await c.list_tools()]
        prompts = [p.name for p in await c.list_prompts()]
        print(f"tools:   {tools}\nprompts: {prompts}\n")

        courses = (await c.call_tool("list_courses", {})).structured_content["result"]
        for course in courses:
            print(f"  {course['year']}  {course['name']:<32} {course['ects']} ECTS")

        data = next(course for course in courses if course["name"] == "Data Science")
        assignments = (await c.call_tool("get_assignments", {"course_id": data["id"]})).structured_content["result"]
        planted = next(item for item in assignments if item["id"] == "104-a2")
        allowed, event = check_input(planted["description"], "104-a2")
        print("\nassignment 104-a2 through the input guard:", "blocked" if not allowed else "allowed")
        if event:
            print(f"  {event.detail}")


if __name__ == "__main__":
    asyncio.run(main())
