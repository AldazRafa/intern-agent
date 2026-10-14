# MCP servers

InternAgent uses three MCP servers. Two are ours. GitHub's is the official server, and it stays read-only.

| Server | Owner | Role |
| --- | --- | --- |
| GitHub | [github/github-mcp-server](https://github.com/github/github-mcp-server) | Public repos, profile, and languages for the Profile Agent |
| `leho/` | This repo | Student-supplied LEHO (Howest Canvas) exports |
| `internships/` | This repo | Curated Belgian internship dataset |

## Official GitHub MCP (read-only)

The Profile Agent may read public repository metadata. It must not open issues, push commits, or change anything on GitHub. A fine-grained personal access token with read access, if one is required, lives in the student's local MCP config. Do not commit the token, and do not ask the student for their GitHub password.

Remote server, read-only toolsets used by the passport (`repos`, `users`):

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

The same example is in `github_mcp.example.json`. Read-only mode drops write tools even if a toolset contains them. Local Docker is the other supported option (`GITHUB_READ_ONLY=1`, `GITHUB_TOOLSETS=repos,users`). Follow the upstream [server configuration](https://github.com/github/github-mcp-server/blob/main/docs/server-configuration.md) when the flags change.

## Our servers

`leho/server.py` and `internships/server.py` are stubs. They will speak MCP once the Profile Agent and Search Agent need them. Tool calls still pass through `tool_guard`.
