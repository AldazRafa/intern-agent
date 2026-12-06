# InternAgent

[![CI](https://github.com/AldazRafa/intern-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/AldazRafa/intern-agent/actions/workflows/ci.yml)

InternAgent is a local internship copilot for one Howest CTAI student. A CV (PDF or `.txt`) plus an optional public GitHub username become an evidence-backed Skill Passport. The app ranks Belgian internships, explains fits and gaps, and helps prepare an application. **The model proposes; code checks** (quotes must appear in the source chunk; drafts cannot invent skills).

Chat can run on Claude (`LLM_PROVIDER=anthropic`) with a one-shot fallback to local `qwen3:8b`. Embeddings, the reranker and the output judge stay on this machine.

## Demo video

One minute, from CV to application, using the fictional sample CV.

https://github.com/user-attachments/assets/b8884f2b-9b29-4a86-8791-5380b572f44f

The same file is in the repository: [docs/img/demo.mp4](docs/img/demo.mp4).

## Screens

| Screen | Route | What it does |
| --- | --- | --- |
| Landing | `/landing` | Public explainer |
| Profile | `/profile` | CV upload (PDF/`.txt`) and optional GitHub username → Skill Passport |
| Courses | `/courses` | Public CTAI ECTS catalog through the LEHO MCP server (no grades in the UI) |
| Matches | `/matches` | Weighted ranking; explanations stream in after the score |
| Prepare | `/prepare` | One interview question at a time, streamed application draft with an evidence check, iRail trip, optional outfit board (fit + dress code) |
| Chat | `/chat` (also a side panel) | Grounded stream by default. Wrench = agent + MCP tools, Steps panel, approval before a write (`track_application`) |
| Applications | `/applications` | Tracker for saved postings |
| Preferences | `/onboarding` | Intent / preferences wizard |
| Admin | `/admin` | Guardrail demo. Listed only when `DEMO_MODE=true` (`start-all.ps1` sets that) |

There is no Metrics screen and no `GET /metrics`.

## Quick start (Windows)

Needs **Python 3.11+**, **Node 22**, and [Ollama](https://ollama.com/download) with at least:

```powershell
ollama pull nomic-embed-text
ollama pull qwen3:8b
```

Optional for the judge: `ollama pull granite3-guardian:2b`. Optional outfit images: `pip install -r requirements-outfit.txt`.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cd frontend; npm ci; cd ..
copy .env.example .env
```

In `.env`, set at least:

| Key | Why |
| --- | --- |
| `LLM_PROVIDER=anthropic` | Chat, drafts, match explanations, agent on Claude Sonnet (`CLAUDE_API_MODEL`) |
| `CLAUDE_API_KEY` | Required for that provider. Topic check uses Haiku (`CLAUDE_API_SMALL_MODEL`) |
| `LLM_FALLBACK=ollama` | Default. One retry on `qwen3:8b` if Claude cannot answer |
| `GEMINI_API_KEY` | Optional. Outfit board when `OUTFIT_IMAGES=1`; otherwise local SD-Turbo |

Then:

```powershell
.\start-all.ps1          # stop-all, start services, then check.ps1 (green/red)
.\stop-all.ps1
.\start-all.ps1 -Dev     # API with --reload
```

Open [http://localhost:5173](http://localhost:5173). Ctrl+C only stops the log view; use `stop-all.ps1` to free the ports.

`start-all.ps1` sets `DEMO_MODE=true`. `check.ps1` treats the **active provider** as OK when it is `claude`. First-time course RAG for grounded chat: `PYTHONPATH=backend python -m app.rag.ingest` (Chroma; gitignored).

## Services and ports

| Port | Service | Started by `start-all.ps1` |
| --- | --- | --- |
| 5173 | Vite dashboard | always |
| 8000 | FastAPI | always |
| 8101 | Internships MCP | always |
| 8102 | LEHO MCP (mock ECTS catalog) | always |
| 8103 | iRail MCP | always |
| 8104 | A2A Matching Agent (`/.well-known/agent-card.json`) | only when `MATCHING_MODE=a2a` |
| 11434 | Ollama | separately (`ollama serve`) |

MCP servers are FastMCP over Streamable HTTP (`/mcp`). Details: [mcp_servers/README.md](mcp_servers/README.md).

## Optional flags

| Flag | Values / default | Effect |
| --- | --- | --- |
| `MATCHING_MODE` | `direct` (default) / `a2a` | Direct = internships MCP `match_internships`. `a2a` = Matching Agent on 8104 (same ranking function) |
| `OUTFIT_IMAGES` | off until `1` | Prepare mood board |
| `IMAGE_PROVIDER` | `auto` / `gemini` / `sd-turbo` | `auto` uses Gemini when `GEMINI_API_KEY` is set, else SD-Turbo |
| `OUTPUT_JUDGE` | `false` | Optional `granite3-guardian:2b` on answers |
| `LEHO_MODE` | `mock` / `canvas` | `canvas` needs `LEHO_TOKEN` (read-only, never commit) |
| `LLM_FALLBACK` | `ollama` / `none` | Claude failure → local `LLM_MODEL` once, or a hard error |
| `DEMO_MODE` | `false` in `.env`; `true` under `start-all.ps1` | Admin + per-request guard switches |
| `MATCH_EXPLAIN_CONCURRENCY` | `3` (1–5) | How many match explanations call the model at once |

All chat/embedding/judge/reranker calls go through `backend/app/llm/client.py`.

Match score (fixed in `backend/app/models/schemas.py`):

`0.40 skills + 0.25 semantic + 0.15 interests + 0.10 location + 0.10 experience`

Explanations cannot add a skill the passport does not contain and do not change the number.

## Architecture

React dashboard → FastAPI. Passport extraction proposes skills; code keeps only quotes that appear in a chunk. Matching is BM25 + vectors in Chroma, fused with RRF (`k=60`); a bge cross-encoder rerank exists for evaluation (`method=rerank`) and is not the live default. The copilot is LangChain `create_agent` / LangGraph with MCP tools and human approval on writes. Diagram and ports: [docs/architecture.md](docs/architecture.md). Decisions: [docs/decisions.md](docs/decisions.md).

## Course techniques

| Technique | Where |
| --- | --- |
| LLMs / Transformers | `backend/app/llm/client.py`: Claude Sonnet (chat) or `qwen3:8b`; Haiku for the topic check |
| RAG + vector DB | Chroma (cosine), BM25, RRF `1/(60+rank)` in `backend/app/rag/` and `backend/app/matching/rankers.py`; optional `BAAI/bge-reranker-v2-m3` |
| Agents | `backend/app/agents/orchestrator.py` (LangChain v1 + LangGraph), HITL on `track_application`, step limit |
| MCP | FastMCP Streamable HTTP: internships 8101, LEHO 8102, iRail 8103. LEHO ships `ui://leho/evidence.html` (MCP App) for hosts that render it |
| A2A | `a2a_servers/matching/server.py` on 8104; coach side `backend/app/agents/a2a_matching.py` |
| Guardrails | Six switches in `GuardLayers`: input, topic, ingestion scan, wrapping, leak check, tool guard; plus an evidence check on answers |
| Diffusion | Optional outfit board: Gemini or local SD-Turbo (`backend/app/outfit.py`), labelled AI-generated, clothes only |
| Fine-tuning | LoRA field-classifier notebook only, not shipped. Zero-shot `qwen3:8b` won. [docs/evaluation.md](docs/evaluation.md), `notebooks/lora_field_classifier.ipynb` |

## Tests (this checkout)

| Suite | Command | Result |
| --- | --- | --- |
| Backend | `pytest -m "not ollama"` | **460 passed** (32 Ollama-marked tests skipped) |
| Frontend | `npm test` in `frontend/` | **52 passed** |

CI also runs `ruff check .` and `npm run build`.

## Repository

```
backend/app/          FastAPI, agents, RAG, guardrails, llm/client.py
mcp_servers/          internships, leho, irail
a2a_servers/matching  A2A Matching Agent
frontend/             React + Vite + Tailwind
skills/               SKILL.md prompts
docs/                 architecture, decisions, evaluation
evaluation/           measured runs
```

Do not commit `.env`, tokens, real CVs, `data/profiles/`, Chroma, or model weights. Fixtures use a fictional student (Lotte Vermeulen).

## Team

Rafael Aldaz, Aghasalim Mustafazada. Howest MCT, CTAI, GenAI.
