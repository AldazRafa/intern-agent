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
            print(f"  {course['id']}  {course['name']:<18} {course['credits']} ECTS")

        grades = (await c.call_tool("get_my_grades", {})).structured_content["result"]
        print("\nscores (weak < 10/20):")
        for g in grades:
            mark = "  <- gap" if g["score"] < 10 else ""
            print(f"  {g['assignment_id']:<7} {g['grade']:>6}{mark}")

        print("\nteacher feedback through the input guard:")
        for g in grades:
            for comment in g["submission_comments"]:
                allowed, event = check_input(comment["comment"], g["assignment_id"])
                if not allowed:
                    print(f"  BLOCKED {event.detail}\n  {comment['comment']}")


if __name__ == "__main__":
    asyncio.run(main())
