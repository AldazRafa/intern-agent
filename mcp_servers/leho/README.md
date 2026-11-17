# LEHO MCP server

Howest's Canvas (LEHO) is a source for the Skill Passport: courses, learning outcomes, and grades.

The default is a mock FastMCP server (`LEHO_MODE=mock`) with fictional, Canvas-shaped data. Real grades are not committed. An optional read-only Canvas token can be set as `LEHO_TOKEN` when `LEHO_MODE=canvas`. The token stays in `.env`.

`server.py` is a stub. The mock, tools, resources, and prompts land in [issue #30](https://github.com/AldazRafa/intern-agent/issues/30).
