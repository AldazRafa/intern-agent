# Frontend

Dashboard for InternAgent. A sidebar and a four-step flow: Profile, Courses, Matches, Prepare. The guardrail demo is the Admin screen and only shows when `DEMO_MODE=true`.

## Install and run

From `frontend/`:

```bash
npm install
npm run dev
```

Open `http://localhost:5173`. Run `npm test` for the navigation tests, `npm run lint` and `npm run build` before a PR. The API base URL is `VITE_API_URL` in `frontend/.env` (see `.env.example`). The default is `http://localhost:8000`.

## Backend

The Courses screen needs the LEHO MCP server as well: `python mcp_servers/leho/server.py` (port 8102).

From the repo root, with the virtual environment active:

```bash
uvicorn app.main:app --reload --app-dir backend
```

Guard switches appear only when `DEMO_MODE=true`. The setting is read once when the server starts, so restart uvicorn after changing it. With demo mode off, the screen says "demo mode off" and the request does not send a `guards` field.

Upload only a fictional CV. The sample student is Lotte Vermeulen. Do not upload a real CV.

## Later

Not in this build: a matching page, streaming and a Stop button, and Docker.
