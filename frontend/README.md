# Frontend

The dashboard is part of the MVP. The UI framework is not chosen yet. See [docs/decisions.md](../docs/decisions.md). This folder is a placeholder on purpose: there is no `package.json` and no Node scaffold.

The dashboard has to show, for each internship:

- title and company
- match percent
- deadline
- missing skills
- status (new, saved, applied, interview, rejected, offer)

A chat panel talks to the copilot. The API that feeds both views will live under `backend/app/api/`.
