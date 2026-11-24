# MCP servers

For the interim, InternAgent runs two FastMCP servers over Streamable HTTP. Both are read-only unless a person approves a write. GitHub evidence is after the interim ([issue #7](https://github.com/AldazRafa/intern-agent/issues/7)).

| Server | Port | Role |
| --- | --- | --- |
| `leho/` | 8102 | Mock LEHO (Howest Canvas) data for a fictional student. `LEHO_MODE=mock` is the default. |
| `internships/` | 8101 | Curated Belgian internship dataset |

Tool calls still pass through the tool guard. See [docs/architecture.md](../docs/architecture.md).

## Mock LEHO

The mock LEHO server ([issue #30](https://github.com/AldazRafa/intern-agent/issues/30), [leho/README.md](leho/README.md)) serves public ECTS courses and outcomes from `leho/data/ctai_courses.json`. Assignments, grades and teacher feedback stay fictional for Lotte Vermeulen and are labelled `FICTIONAL`. It does not ask for a password. `LEHO_MODE=canvas` is optional and reads `LEHO_TOKEN` from the environment. That token is read-only, never committed, and never logged.

## Internships

`internships/server.py` is a stub until [issue #9](https://github.com/AldazRafa/intern-agent/issues/9). It will expose search, a single posting, and matching as tools, plus resources and a prompt.

## GitHub (after the interim)

Public repository metadata may be read later. The agent must not open issues, push commits, or change anything on GitHub. A token, if one is required, stays in local config. Do not commit it.

Remote server, read-only toolsets (`repos`, `users`):

```json
{
  "mcpServers": {
    "github": {
      "type": "http",
      "url": "https://api.githubcopilot.com/mcp/",
      "headers": {
        "X-MCP-Toolsets": "repos,users",
        "X-MCP-Readonly": "true"
      }
    }
  }
}
```

The same example is in `github_mcp.example.json`.
