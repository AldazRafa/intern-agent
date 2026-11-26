# InternAgent

[![CI](https://github.com/AldazRafa/intern-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/AldazRafa/intern-agent/actions/workflows/ci.yml) ![AI-assisted](https://img.shields.io/badge/AI--assisted-Claude%20Code%20%26%20Cursor-blueviolet)

> [!NOTE]
> **AI-assisted project.** Parts of the code and the docs in this repository were written with AI coding assistants (Claude Code and Cursor). Every change went through a pull request and was reviewed and tested by the team. The app itself runs only local models through Ollama.

InternAgent is a local, privacy-first internship copilot for Howest students. The student says what they want (role, location, timing) and/or uploads a CV. The system reads the evidence it is allowed to see, builds an evidence-backed Skill Passport, and ranks internships with an explainable score. It also drafts grounded applications; the student approves anything that is saved. Those drafts are scheduled after the interim defence.

Evidence for the interim is the CV (including a LinkedIn "Save to PDF" export) and LEHO courses and grades. LEHO is read through a mock LEHO MCP server by default. An optional read-only Canvas token can be set later; it is never committed. GitHub evidence comes after the interim. Every skill in the passport needs a source. A skill with no source is invalid.

Ranking uses hybrid retrieval (BM25 + vector, fused with reciprocal rank fusion, then `bge-reranker-v2-m3`) and a fixed score:

`0.40 skills + 0.25 semantic + 0.15 interests + 0.10 location + 0.10 experience`

An LLM rerank then writes an explanation and the skill gaps. It can break ties. It does not change the numeric score, and it cannot add a skill the passport does not contain.

This repository is the skeleton from PR #1. `GET /health` works. The other Python modules are stubs. The sections below are the plan in [#29](https://github.com/AldazRafa/intern-agent/issues/29) and issues #2–#35.

After the interim, the extensions are interview travel and accommodation planning, diffusion outfit images, LoRA fine-tuning, and an MCP App inside chat.

## Course topics

| Topic | Why it is in InternAgent |
| --- | --- |
| Transformers | Local instruct models do extraction, tool calling, and explanations. `qwen3:8b` is the working default because it supports tool calling in Ollama. The model we keep is the one that wins the benchmark, not the tag we started with. |
| Diffusion | After the interim, a local diffusion model can suggest interview-outfit images ([#26](https://github.com/AldazRafa/intern-agent/issues/26)). It stays off the defence path. |
| GenAI in practice | Structured output (a JSON schema, not a polite prompt), short system prompts, and layered guardrails. The match score is explainable. Hiring support is high-risk under the EU AI Act, so a person approves writes. |
| Vector DB and RAG | Chroma stores CV, LEHO, and posting chunks with ids, so a claim can cite a chunk. Hybrid search keeps exact tokens such as `C#` and `SQL` that vectors miss. Retrieved text is data, not instructions. |
| Agents | One copilot, built with LangChain v1 `create_agent` and LangGraph, calls MCP tools. Write tools pause for approval. A step limit stops loops. |
| MCP | FastMCP 4 servers expose tools, resources, and prompts over Streamable HTTP. The mock LEHO server gives a privacy-safe, repeatable demo without real grades. Servers are read-only unless a person approves a write. |
| Fine-tuning | After the interim, a small LoRA classifier can predict internship field and is compared with zero-shot `qwen3:8b` ([#25](https://github.com/AldazRafa/intern-agent/issues/25)). Training stays on free local or Colab compute. |

## Stack

- **Models.** [Ollama](https://ollama.com/) only. Chat default `qwen3:8b`. Embeddings baseline `nomic-embed-text`, with EmbeddingGemma compared in evaluation. Output judge `granite3-guardian:2b`. Optional: the Claude API for chat (`LLM_PROVIDER=anthropic`, `CLAUDE_API_KEY` in `.env`); embeddings stay local. Calls go through `backend/app/llm/client.py`.
- **Retrieval.** ChromaDB with cosine distance set in collection configuration. Rankers: BM25, vector, hybrid RRF (`1/(60+rank)`), then cross-encoder `BAAI/bge-reranker-v2-m3`.
- **MCP.** `mcp_servers/leho` (port 8102) and `mcp_servers/internships` (port 8101), FastMCP 4 over Streamable HTTP.
- **A2A.** `a2a_servers/matching` (port 8104): the Matching Agent as its own Agent2Agent service. Run `python a2a_servers/matching/server.py`, set `MATCHING_MODE=a2a` and the agent hands matching to it ([#45](https://github.com/AldazRafa/intern-agent/issues/45)). The Agent Card is at `http://127.0.0.1:8104/.well-known/agent-card.json`.
- **Agent.** LangChain v1 `create_agent` + LangGraph, with human approval for write actions.
- **Guardrails.** Input normalisation and EN/NL regex, document wrapping, ingestion scan, trusted-source filter, tool guard, least privilege, `granite3-guardian` output judge, evidence check, step limit.
- **API.** FastAPI.
- **Dashboard.** React + Vite + TypeScript + Tailwind + shadcn/ui. This interim build has Passport and Guardrails. Matches, Agent trace, Metrics, and a chat panel come later.
- **Evaluation.** Precision@K and NDCG for keyword (BM25) vs vector vs hybrid vs the full system, unsupported-claim rate, attack success rate on a held-out attack set, and inter-annotator agreement (Cohen's kappa from two labellers). Matching eval also reports MRR. Rules are written on the dev split only.

Weights live in `backend/app/models/schemas.py`. Component scores are in `[0, 1]`. The dashboard shows the weighted total as a percent.

## Repository

```
.
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, GET /health
│   │   ├── api/                    # dashboard routes (stub)
│   │   ├── agents/                 # profile, search, matching, application, orchestrator
│   │   ├── onboarding/             # preferences and prompt assembly (wizard is after the interim)
│   │   ├── guardrails/             # input, retrieval, tool, output (layers land in step 5)
│   │   ├── rag/                    # ingest, embeddings, vector store, retriever
│   │   ├── llm/client.py           # only module that talks to a model
│   │   └── models/schemas.py       # shared contracts, including match weights
│   └── tests/                      # test_health.py
├── mcp_servers/
│   ├── leho/                       # mock LEHO FastMCP server (default)
│   └── internships/                # internships FastMCP server
├── a2a_servers/
│   └── matching/                   # Matching Agent over A2A (port 8104)
├── frontend/                       # React dashboard (step 7)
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

## Build order

The checklist, dates, and owners are in [#29](https://github.com/AldazRafa/intern-agent/issues/29). Interim practice defence: **Wed 25 Nov 2026, 09:15–09:30**. Final target: **Sun 6 Dec 2026, 23:59**.

Critical path: #2 → #5 → #12 → #10 → #13 → #14 → #19 → #20/#21 → #23/#24 → #35. Guardrails are built before the agent.

### Interim (through 25 Nov)

1. **Foundation.** Config and the LLM client ([#2](https://github.com/AldazRafa/intern-agent/issues/2)). CI with pytest and ruff ([#3](https://github.com/AldazRafa/intern-agent/issues/3)).
2. **Passport.** CV and LinkedIn PDF to citeable chunks ([#5](https://github.com/AldazRafa/intern-agent/issues/5)). Evidence-backed Skill Passport ([#12](https://github.com/AldazRafa/intern-agent/issues/12)).
3. **Mock LEHO and data.** Mock LEHO server, `LEHO_MODE=mock|canvas` ([#30](https://github.com/AldazRafa/intern-agent/issues/30), supersedes #8). Vacancy cleaning ([#31](https://github.com/AldazRafa/intern-agent/issues/31)). Curated Belgian listings, at least 30% Dutch ([#4](https://github.com/AldazRafa/intern-agent/issues/4)). Internships FastMCP server ([#9](https://github.com/AldazRafa/intern-agent/issues/9)).
4. **RAG and matching.** Chroma, cosine via configuration ([#10](https://github.com/AldazRafa/intern-agent/issues/10)). BM25, vector, hybrid RRF, reranker ([#13](https://github.com/AldazRafa/intern-agent/issues/13)). Weighted score and LLM rerank ([#14](https://github.com/AldazRafa/intern-agent/issues/14)).
5. **Guardrails.** Held-out attack set ([#33](https://github.com/AldazRafa/intern-agent/issues/33)). Normalisation and EN/NL input guard ([#15](https://github.com/AldazRafa/intern-agent/issues/15)). Wrapping, ingestion scan, trusted-source filter, tool guard, least privilege ([#16](https://github.com/AldazRafa/intern-agent/issues/16)). Output judge, evidence check, step limit ([#17](https://github.com/AldazRafa/intern-agent/issues/17)).
6. **Agent.** `create_agent` + LangGraph, MCP tools, human approval, trace ([#19](https://github.com/AldazRafa/intern-agent/issues/19)).
7. **Dashboard.** FastAPI endpoints ([#20](https://github.com/AldazRafa/intern-agent/issues/20)). React screens ([#21](https://github.com/AldazRafa/intern-agent/issues/21)).
8. **Evaluation and defence.** Two labellers and Cohen's kappa ([#32](https://github.com/AldazRafa/intern-agent/issues/32)). Precision@K, NDCG, MRR ([#23](https://github.com/AldazRafa/intern-agent/issues/23)). Unsupported-claim rate and attack success rate ([#24](https://github.com/AldazRafa/intern-agent/issues/24)). Deck, demo script, backup video ([#35](https://github.com/AldazRafa/intern-agent/issues/35)).

### After the interim (26 Nov – 6 Dec)

- MCP App inside chat, `ui://leho/evidence.html` ([#34](https://github.com/AldazRafa/intern-agent/issues/34))
- Application Agent: CV text and email from passport evidence only ([#18](https://github.com/AldazRafa/intern-agent/issues/18))
- Dashboard extras and the onboarding wizard ([#22](https://github.com/AldazRafa/intern-agent/issues/22), [#11](https://github.com/AldazRafa/intern-agent/issues/11))
- LinkedIn data-export parser ([#6](https://github.com/AldazRafa/intern-agent/issues/6)) and read-only GitHub evidence ([#7](https://github.com/AldazRafa/intern-agent/issues/7))
- Interview preparation grounded in the posting and the passport ([#27](https://github.com/AldazRafa/intern-agent/issues/27)). Travel and accommodation planning stays a separate extension, off the internships server.
- LoRA field classifier ([#25](https://github.com/AldazRafa/intern-agent/issues/25)) and diffusion outfit images ([#26](https://github.com/AldazRafa/intern-agent/issues/26))
- Final report, diagrams, and demo ([#28](https://github.com/AldazRafa/intern-agent/issues/28))

For the interim demo, preferences are a small form or JSON. The multi-step wizard is [#11](https://github.com/AldazRafa/intern-agent/issues/11).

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

- The app does not scrape LinkedIn. A student uploads their own PDF. A fuller LinkedIn export parser is after the interim.
- The demo uses fictional LEHO data from the mock server. `LEHO_MODE=canvas` needs `LEHO_TOKEN`, a read-only Canvas token kept in `.env` and never logged.
- GitHub, when it is added, is read-only. A token stays in local config.
- `data/profiles/` and `data/leho_samples/` are gitignored.
- External text is wrapped as data. The guardrail layers above are part of the interim, not optional polish.
- Drafts may not claim a skill, project, or grade the passport does not support.
