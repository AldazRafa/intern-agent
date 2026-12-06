# MCP servers

InternAgent talks to three FastMCP servers over Streamable HTTP. `start-all.ps1` starts all three. Tool calls still go through the tool guard. See [docs/architecture.md](../docs/architecture.md).

| Server | Port | Role |
| --- | --- | --- |
| `internships/` | 8101 | Search, fetch, and match Belgian intern/junior postings (`search_internships`, `get_internship`, `match_internships`) |
| `leho/` | 8102 | Public Howest CTAI ECTS catalog (`list_courses`, outcomes, assignments). Mock mode by default. MCP App: `show_evidence` → `ui://leho/evidence.html` |
| `irail/` | 8103 | Live NMBS/SNCB connections (`get_connections`, `plan_interview_trip`) |

Read-only unless a person approves a write in the copilot (the write tool is not on these servers).

## GitHub evidence

Public repos are **not** an MCP server. Profile sends an optional username; `backend/app/integrations/github_evidence.py` calls the GitHub REST API (60 req/h unauthenticated, or `GITHUB_TOKEN` in `.env`). No OAuth, no private repos.

`github_mcp.example.json` is only an example of a read-only remote GitHub MCP config. The app does not load it.

## Mock LEHO

[leho/README.md](leho/README.md). Courses and outcomes come from `leho/data/ctai_courses.json` (public ECTS). The Courses screen shows that catalog only; it does not show grades. `LEHO_MODE=canvas` is optional and needs `LEHO_TOKEN` (read-only, never committed, never logged).
