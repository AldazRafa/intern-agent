# LEHO MCP server

Mock LEHO (Howest Canvas) server for the Skill Passport: courses, learning outcomes, assignments with rubrics, grades and feedback for a fictional student. See [data/README.md](data/README.md).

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
| Tool | `list_courses(term=None)` | id, code, name, credits, teacher |
| Tool | `get_course_outcomes(course_id)` | ECTS-style outcomes |
| Tool | `get_assignments(course_id)` | rubric and `outcome_ids` |
| Tool | `get_my_grades(course_id=None)` | scores and feedback, feedback wrapped in `<untrusted>` |
| Resource | `leho://courses` | all courses as JSON |
| Resource | `leho://course/{course_id}/syllabus` | outcomes and assignments as markdown |
| Prompt | `skills_from_course(course_id)` | extract skills with an outcome or assignment id as source |
| Prompt | `explain_gap(internship_id)` | compare LEHO evidence with a posting |

All tools are read-only (`readOnlyHint`). An unknown `course_id` returns an error that lists the known ids.

## Modes

`LEHO_MODE=mock` (default) reads `data/*.json`. `LEHO_MODE=canvas` needs `LEHO_TOKEN` and stops with a clear message without it. The Canvas adapter itself is not built yet; the mock is the demo path. The token is never printed.

## Tests

```bash
pytest backend/tests/test_leho_server.py
```
