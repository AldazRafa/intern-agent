# InternAgent

[![CI](https://github.com/AldazRafa/intern-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/AldazRafa/intern-agent/actions/workflows/ci.yml) ![AI-assisted](https://img.shields.io/badge/AI--assisted-Claude%20Code%20%26%20Cursor-blueviolet)

> [!NOTE]
> **AI-assisted project.** Parts of the code and the docs in this repository were written with AI coding assistants (Claude Code and Cursor). Every change went through a pull request and was reviewed and tested by the team. The app itself runs only local models through Ollama.

InternAgent is a local, privacy-first internship copilot for Howest students. The student says what they want (role, location, timing) and/or uploads a CV. The system reads the evidence it is allowed to see, builds an evidence-backed Skill Passport, and ranks internships with an explainable score. It also drafts grounded applications; the student approves anything that is saved.

Evidence is the CV (including a LinkedIn "Save to PDF" export) and the public Howest course list. LEHO is read through a mock LEHO MCP server by default. Courses shows that catalog only. Fictional grades and teacher comments were removed. An optional read-only Canvas token can be set later; it is never committed. Public GitHub repositories are a third, optional source. Every skill in the passport needs a source. A skill with no source is invalid.

Ranking uses hybrid retrieval (BM25 + vector, fused with reciprocal rank fusion, then `bge-reranker-v2-m3`) and a fixed score:

`0.40 skills + 0.25 semantic + 0.15 interests + 0.10 location + 0.10 experience`

An LLM rerank then writes an explanation and the skill gaps. It can break ties. It does not change the numeric score, and it cannot add a skill the passport does not contain.

The prototype runs end to end: onboarding, passport, matches, prepare (gaps, courses, interview), applications, a grounded chat with an agent, and guardrails. The build history is in [#29](https://github.com/AldazRafa/intern-agent/issues/29); the measured results live in `evaluation/results` and [docs/evaluation.md](docs/evaluation.md), not on a dashboard screen.

## Course topics

| Topic | Why it is in InternAgent |
| --- | --- |
| Transformers | Local instruct models do extraction, tool calling, and explanations. `qwen3:8b` is the working default because it supports tool calling in Ollama. The model we keep is the one that wins the benchmark, not the tag we started with. |
| Diffusion | An optional SD-Turbo mood board suggests an interview outfit from the dress code ([#26](https://github.com/AldazRafa/intern-agent/issues/26)). It stays off the defence path. |
| GenAI in practice | Structured output (a JSON schema, not a polite prompt), short system prompts, and layered guardrails. The match score is explainable. Hiring support is high-risk under the EU AI Act, so a person approves writes. |
| Vector DB and RAG | Chroma stores CV, LEHO, and posting chunks with ids, so a claim can cite a chunk. Hybrid search keeps exact tokens such as `C#` and `SQL` that vectors miss. Retrieved text is data, not instructions. |
| Agents | One copilot, built with LangChain v1 `create_agent` and LangGraph, calls MCP tools. Write tools pause for approval. A step limit stops loops. |
| MCP | FastMCP 4 servers expose tools, resources, and prompts over Streamable HTTP. The mock LEHO server serves the public Howest course catalog, with no fictional grades. Servers are read-only unless a person approves a write. |
| Fine-tuning | A small LoRA classifier predicts the internship field and is compared with zero-shot `qwen3:8b` (zero-shot won) ([#25](https://github.com/AldazRafa/intern-agent/issues/25)). Training stays on free local or Colab compute. |

## Stack

- **Models.** [Ollama](https://ollama.com/) only. Chat default `qwen3:8b`. Embeddings baseline `nomic-embed-text`, with EmbeddingGemma compared in evaluation. Output judge `granite3-guardian:2b`. Optional: the Claude API for chat (`LLM_PROVIDER=anthropic`, `CLAUDE_API_KEY` in `.env`); embeddings stay local. Calls go through `backend/app/llm/client.py`.
- **Retrieval.** ChromaDB with cosine distance set in collection configuration. Rankers: BM25, vector, hybrid RRF (`1/(60+rank)`), then cross-encoder `BAAI/bge-reranker-v2-m3`.
- **MCP.** `mcp_servers/leho` (port 8102) and `mcp_servers/internships` (port 8101), FastMCP 4 over Streamable HTTP.
- **A2A.** `a2a_servers/matching` (port 8104): the Matching Agent as its own Agent2Agent service. Run `python a2a_servers/matching/server.py`, set `MATCHING_MODE=a2a` and the agent hands matching to it ([#45](https://github.com/AldazRafa/intern-agent/issues/45)). The Agent Card is at `http://127.0.0.1:8104/.well-known/agent-card.json`.
- **Agent.** LangChain v1 `create_agent` + LangGraph, with human approval for write actions.
- **Guardrails.** Input normalisation and EN/NL regex, document wrapping, ingestion scan, trusted-source filter, tool guard, least privilege, `granite3-guardian` output judge, evidence check, step limit.
- **API.** FastAPI.
- **Dashboard.** React + Vite + TypeScript + Tailwind + shadcn/ui. Screens: Landing, Onboarding, Profile (Skill Passport), Courses, Matches, Prepare, Applications, Chat, and Admin (guardrails and agent trace, demo mode only). Evaluation numbers are in `docs/evaluation.md`, not in the dashboard.
- **Evaluation.** Precision@K and NDCG for keyword (BM25) vs vector vs hybrid vs the full system, unsupported-claim rate, attack success rate on a held-out attack set, and inter-annotator agreement (Cohen's kappa from two labellers). Matching eval also reports MRR. Rules are written on the dev split only.

Weights live in `backend/app/models/schemas.py`. Component scores are in `[0, 1]`. The dashboard shows the weighted total as a percent.

## Repository

```
.
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, GET /health
│   │   ├── api/                    # dashboard routes
│   │   ├── agents/                 # profile, search, matching, application, orchestrator
│   │   ├── onboarding/             # Intent Builder wizard and prompt assembly
│   │   ├── guardrails/             # input, topic, retrieval, tool, output
│   │   ├── rag/                    # ingest, embeddings, vector store, retriever
│   │   ├── llm/client.py           # only module that talks to a model
│   │   └── models/schemas.py       # shared contracts, including match weights
│   └── tests/                      # pytest suite (441 tests without Ollama)
├── mcp_servers/
│   ├── leho/                       # mock LEHO FastMCP server (default)
│   ├── internships/                # internships FastMCP server
│   └── irail/                      # Belgian train connections (FastMCP)
├── a2a_servers/
│   └── matching/                   # Matching Agent over A2A (port 8104)
├── frontend/                       # React dashboard
├── data/                           # internships, local profiles (gitignored)
├── evaluation/                     # matching, grounding, guardrails
├── docs/
│   ├── architecture.md
│   └── decisions.md
├── .env.example
└── requirements.txt
```

## Quick start (macOS, 10 commands)

From the repo root. Each server runs in its own terminal (or add `&`). Windows: same commands with `.venv\Scripts\activate` and `copy`.

```bash
ollama pull qwen3:8b && ollama pull nomic-embed-text
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
PYTHONPATH=backend python -m app.rag.ingest
python mcp_servers/leho/server.py
python mcp_servers/internships/server.py
python mcp_servers/irail/server.py
uvicorn app.main:app --reload --app-dir backend
cd frontend && npm ci && npm run dev
```

Open `http://localhost:5173`. The ingest step embeds the CTAI courses once; a second run embeds nothing. Optional: `ollama pull granite3-guardian:2b` (judge), `python a2a_servers/matching/server.py` with `MATCHING_MODE=a2a`, and `pip install -r requirements-outfit.txt` with `OUTFIT_IMAGES=1`. Architecture: [docs/architecture.md](docs/architecture.md).

## Setup

Python 3.11 or newer. The same model names are used on both machines. Nothing in the repo assumes CUDA. The install steps and model pulls are in [docs/setup.md](docs/setup.md).

Install [Ollama](https://ollama.com/download), then pull the working chat model and the baseline embedding model:

```bash
ollama pull qwen3:8b
ollama pull nomic-embed-text
```

On Windows with an NVIDIA GPU, the Ollama installer uses the GPU when the driver is present. On macOS Apple Silicon, Ollama uses Metal (installer or `brew install ollama`).

Optional pulls for later steps: `ollama pull embeddinggemma` (embedding comparison) and `ollama pull granite3-guardian:2b` (output judge).

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --app-dir backend
pytest
```

### Run everything on Windows

From the repo root, after the virtual environment exists:

```powershell
.\start-all.ps1
```

That starts LEHO (8102), internships (8101), iRail (8103), the API (8000), and the dashboard (5173) in one window. Ollama stays separate (`ollama serve`). From another window, `.\stop-all.ps1` stops those five. Ctrl+C only stops the log view.

**macOS (Apple Silicon)**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --app-dir backend
pytest
```

`http://127.0.0.1:8000/health` returns `{"ok": true, "model": "qwen3:8b", "demo_mode": false}` when that is the model in `.env` and `DEMO_MODE` is false. The probe does not call Ollama, so the test passes before a model is pulled.

The dashboard lives in `frontend/`. See [frontend/README.md](frontend/README.md). The React app is [issue #21](https://github.com/AldazRafa/intern-agent/issues/21).

## Status (6 Dec 2026)

Built, with the issue that holds each part:

| Part | Issues |
| --- | --- |
| Config, LLM client, CI (ruff + pytest) | #2, #3 |
| CV and LinkedIn PDF to chunks, LinkedIn export, GitHub evidence, Skill Passport | #5, #6, #7, #12 |
| Mock LEHO MCP server (public CTAI ECTS catalog), internships and iRail MCP servers, MCP App evidence viewer | #30, #9, #46, #34 |
| Job data: Adzuna/Jooble collection and cleaning, datasheet | #4, #31 |
| RAG and matching: Chroma, BM25, vector, RRF, reranker, weighted score, explained fits and gaps | #10, #13, #14 |
| Guardrails: attack set, input guard v2, wrapping, ingestion scan, tool guard, output checks | #33, #15, #16, #17 |
| Agent (LangChain v1 + LangGraph, MCP tools, human approval, trace), Matching Agent over A2A | #19, #45 |
| Dashboard and API: onboarding wizard, prepare step, applications tracker | #20, #21, #11, #22, #27 |
| Drafts from evidence only (CV highlights, email), outfit mood board, LoRA field classifier | #18, #26, #25 |
| Evaluation: matching (P@5, NDCG@10, MRR), grounding, attack success rate per layer | #23, #24 |

Open: two independent human labellers and Cohen's kappa for the matching labels ([#32](https://github.com/AldazRafa/intern-agent/issues/32)). Until then the matching numbers use provisional labels from the local model, marked as such in [docs/evaluation.md](docs/evaluation.md).

## How we work

- One issue per branch, named `feat/<issue-number>-short-name`. No commits directly on `main`.
- One PR per issue. The other teammate reviews it, and can run it, before it merges to `main`.
- Owner labels are suggestions. Either teammate may take an issue. Comment `I'm on this` first.
- AI coding agents are allowed. Give the agent the issue number, and point it at this file, [docs/architecture.md](docs/architecture.md), [docs/decisions.md](docs/decisions.md), and `backend/app/models/schemas.py`.
- Do not commit secrets, `.env`, tokens, Chroma data, or model weights.
- Do not commit personal data: real CVs, LinkedIn or LEHO exports, or grades. Synthetic fixtures only.
- No paid API except the optional Claude API for chat, off by default.

## Team

Rafael Aldaz and Aghasalim (Salim) Mustafazada. Howest MCT, CTAI, GenAI course.

## Safety

- The app does not scrape LinkedIn. A student uploads their own PDF or LinkedIn data export.
- The demo uses fictional LEHO data from the mock server. `LEHO_MODE=canvas` needs `LEHO_TOKEN`, a read-only Canvas token kept in `.env` and never logged.
- GitHub evidence reads public repositories only. A token, if used, stays in local config.
- `data/profiles/` and `data/leho_samples/` are gitignored.
- External text is wrapped as data. The guardrail layers above are part of the product, not optional polish.
- Drafts may not claim a skill, project, or grade the passport does not support.
