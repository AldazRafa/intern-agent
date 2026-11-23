# Frontend

Interim dashboard for InternAgent. Two screens: Passport and Guardrails.

## Install and run

From `frontend/`:

```bash
npm install
npm run dev
```

Open `http://localhost:5173`. The API base URL is `VITE_API_URL` in `frontend/.env` (see `.env.example`). The default is `http://localhost:8000`.

## Backend

From the repo root, with the virtual environment active:

```bash
uvicorn app.main:app --reload --app-dir backend
```

Guard switches appear only when `DEMO_MODE=true`. The setting is read once when the server starts, so restart uvicorn after changing it. With demo mode off, the screen says "demo mode off" and the request does not send a `guards` field.

Upload only a fictional CV. The sample student is Lotte Vermeulen. Do not upload a real CV.

## Later

Not in this build: a matching page, streaming and a Stop button, and Docker.
