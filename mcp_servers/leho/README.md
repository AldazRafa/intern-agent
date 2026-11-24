# LEHO MCP server

Mock LEHO (Howest Canvas) server for the Skill Passport. Courses and learning outcomes are the public ECTS catalog. Assignments, grades and feedback are fictional for Lotte Vermeulen. See [data/README.md](data/README.md).

## Run

```bash
python mcp_servers/leho/server.py
```

Streamable HTTP on `http://127.0.0.1:8102/mcp`. Inspect it with:

```bash
npx @modelcontextprotocol/inspector
```

and connect to that URL (transport: Streamable HTTP).

## What it exposes

| Kind | Name | Notes |
| --- | --- | --- |
| Tool | `list_courses(term=None)` | public catalog: id, code, name, year, semester, ects |
| Tool | `get_course_outcomes(course_id)` | learning outcomes from the ECTS sheet |
| Tool | `get_assignments(course_id)` | rubric and `outcome_ids` |
| Tool | `get_my_grades(course_id=None)` | scores and feedback, feedback wrapped in `<untrusted>` |
| Tool | `show_evidence(skill=None)` | MCP App: opens `ui://leho/evidence.html` in hosts that support MCP Apps |
| Tool | `get_evidence_data(skill=None)` | app-only (`visibility=["app"]`): evidence rows for the viewer |
| Resource | `ui://leho/evidence.html` | the evidence viewer, one HTML file, data only via `tools/call` |
| Resource | `leho://courses` | all courses as JSON |
| Resource | `leho://course/{course_id}/syllabus` | outcomes and assignments as markdown |
| Prompt | `skills_from_course(course_id)` | extract skills with an outcome or assignment id as source |
| Prompt | `explain_gap(internship_id)` | compare LEHO evidence with a posting |

All tools are read-only (`readOnlyHint`). An unknown `course_id` returns an error that lists the known ids.

## Modes

`python mcp_servers/leho/server.py` loads the repo-root `.env` before it reads `LEHO_MODE`, `LEHO_TOKEN`, `LEHO_HOST` and `LEHO_PORT`. A variable already set in the environment is left as it is. Host and port default to `127.0.0.1` and `8102`.

`LEHO_MODE=mock` (default) reads `data/`. Courses and outcomes are the public ECTS catalog in `data/ctai_courses.json`. Assignments, grades and feedback stay fictional for Lotte and are labelled `FICTIONAL`. `LEHO_MODE=canvas` needs `LEHO_TOKEN` and stops with a clear message without it. The Canvas adapter itself is not built yet. The token is never printed. Teacher feedback and rubric comments are escaped with `escape_tags` before they go inside `<untrusted source="leho_feedback">`, so a `</untrusted>` in the text cannot close the fence.

## Tests

```bash
pytest backend/tests/test_leho_server.py
```
