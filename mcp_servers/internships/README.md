# Internships MCP server (#9)

Read-only FastMCP server over the Belgian intern and junior postings in `data/jobs/postings.json` (252 postings, #4), or the 20 starter postings when that file is missing. Posting text is untrusted job-site text and is returned inside `<untrusted source="job_posting">` tags.

| Kind | Name | What |
| --- | --- | --- |
| tool | `search_internships(query, domain?, location?, level?, k=10)` | BM25 + vector search, fused with RRF |
| tool | `get_internship(internship_id)` | One posting with requirements, URL and description |
| tool | `match_internships(k=5, student_id?)` | The weighted score for the current student (the last CV upload, saved by `POST /passport` in `data/profiles/`, gitignored), with the requirements covered and missing |
| resource | `internships://{internship_id}` | The full posting as markdown |
| resource | `internships://domains` | Domains and counts |
| prompt | `explain_match(internship_id)` | "Explain how I fit this posting" |

Bad input (empty query, unknown level, domain or id, k out of range) raises an error that says what to do, so a model can retry.

## Run

```bash
python mcp_servers/internships/server.py          # Streamable HTTP on http://127.0.0.1:8101/mcp
fastmcp list http://127.0.0.1:8101/mcp            # shows the 3 tools
npx @modelcontextprotocol/inspector               # connect to http://127.0.0.1:8101/mcp, Streamable HTTP
```

The vector index of the full set lives in `chroma_data/internships/`, apart from the starter index of the API. The first search embeds the postings once.

Tests: `backend/tests/test_internships_server.py` (in-memory FastMCP client, fake embedder, no network).
