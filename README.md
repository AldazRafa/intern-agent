# InternAgent

InternAgent is an evidence-grounded internship copilot for third-year students at Howest. It builds a skill profile from material the student already has, ranks Belgian internships with an explicit score, and drafts applications that stay inside that evidence.

LEHO is Howest's Canvas LMS. The MVP is due on 6 December 2026. The team is Aghasalim Mustafazada and Rafael Aldaz. The project is teacher-approved.

Chat and embeddings run on local open models through [Ollama](https://ollama.com/). There is no paid OpenAI API. A small Azure student credit (about 30 EUR) is reserved for fine-tuning and the demo.

## Problem

Students apply for internships with a CV, a GitHub account, and a year of coursework, then rewrite the same story for every posting. Generic boards do not see LEHO projects or repositories, and generated applications invent skills. InternAgent keeps every recommended skill and every application sentence tied to a source the student supplied.

## Features

### Core (MVP)

- **Intent Builder.** Multiple-choice onboarding that emits a structured preferences JSON.
- **Profile Agent.** Ingests a CV or LinkedIn PDF upload, GitHub through the official GitHub MCP server (read-only), and LEHO exports through our own MCP server.
- **Verified Skill Passport.** Every skill has one or more evidence sources. A skill with no source is invalid.
- **Retrieval.** Chunks are embedded and stored in Chroma.
- **Internship Search Agent.** Curated Belgian internships first. Live search is later.
- **Matching Agent.** Fixed weights, then an LLM rerank with an explanation and skill gaps:
  `0.40 skills + 0.25 semantic + 0.15 interests + 0.10 location + 0.10 experience`.
- **Application Agent.** Tailored CV text and email. No claim without passport evidence.
- **Prompt Composer.** Builds model context from preferences, the passport, retrieved data, and the safety policy.
- **Guardrails.** `input_guard`, `retrieval_guard` (external content is data, not instructions), `tool_guard`, and `output_guard` (unsupported-claim check).
- **Dashboard and chat.** Internships, match percent, deadline, missing skills, status, and a copilot.

### Extensions

These are optional and do not block the MVP:

- Interview preparation.
- Travel and hotel logistics.
- Diffusion model images of an interview outfit (syllabus week 3).
- A small LoRA classifier for internship field (syllabus week 9).
- Master's and pre-master's recommendations.

## Architecture

```mermaid
flowchart TD
  student[Student]
  wizard[Intent Builder]
  prefs[Preferences JSON]
  profile[Profile Agent]
  passport[Skill Passport]
  search[Internship Search Agent]
  chroma[(Chroma)]
  match[Matching Agent]
  apply[Application Agent]
  dash[Dashboard and chat]
  composer[Prompt Composer]
  ollama[Ollama local models]

  student --> wizard --> prefs
  cv[CV or LinkedIn PDF upload] --> profile
  gh[GitHub MCP read-only] --> profile
  leho[LEHO MCP] --> profile
  profile --> passport
  passport --> chroma
  dataset[Belgian internship dataset] --> search
  prefs --> match
  passport --> match
  chroma --> match
  search --> match
  match --> apply --> dash
  match --> dash
  prefs --> composer
  passport --> composer
  chroma --> composer
  composer --> ollama
```

The Matching Agent calls Ollama for the rerank. Azure is an optional fallback for fine-tuning and the demo, drawn as a side path in [docs/architecture.md](docs/architecture.md). Guardrail placement and the score formula are in that document too.

## Course techniques

| Syllabus | Topic | Where it lands in InternAgent |
| --- | --- | --- |
| W1–W2 | Transformers | Local instruct models (`qwen2.5:7b` or `llama3.1:8b`) and embedding models behind `app/llm/client.py` |
| W3 | Diffusion | Optional extension: interview outfit images |
| W4 | GenAI in practice | Prompt Composer, guardrails, grounded CV and email, dashboard copilot |
| W5–W6 | Vector DBs and RAG | Chroma, ingest, retriever; retrieved pages stay data, not instructions |
| W7 | Agents | Profile, Search, Matching, Application, and the orchestrator |
| W8 | MCP | Official GitHub MCP (read-only), plus our LEHO and internships servers |
| W9 | Fine-tuning | Optional LoRA experiment: an internship-field classifier. Azure credits are reserved for this or the demo |

## Repository

```
.
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, GET /health
│   │   ├── api/                    # dashboard routes (stub)
│   │   ├── agents/                 # profile, search, matching, application, orchestrator
│   │   ├── onboarding/             # intent_builder, prompt_composer
│   │   ├── guardrails/             # input, retrieval, tool, output
│   │   ├── rag/                    # ingest, embeddings, vector_store, retriever
│   │   ├── llm/client.py           # only module that talks to a model provider
│   │   └── models/                 # SkillPassport, Preferences, Internship, Match
│   └── tests/                      # test_health.py
├── mcp_servers/
│   ├── leho/                       # our LEHO MCP server
│   ├── internships/                # our internships MCP server
│   └── github_mcp.example.json     # official GitHub MCP, read-only
├── frontend/                       # README only; framework not chosen
├── data/                           # internships, leho_samples, profiles
├── evaluation/                     # matching, grounding, guardrails
├── docs/
│   ├── architecture.md
│   └── decisions.md
├── .env.example
└── requirements.txt
```

`GET /health` is implemented. Other Python modules are docstrings and TODO stubs. Pydantic models in `backend/app/models/schemas.py` are real so the later agents share one contract.

## Getting started

Install [Ollama](https://ollama.com/download), then pull the default chat model and the embedding model:

```bash
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

`qwen2.5:7b` is the instruct model used for generation and tool calling. To use Llama instead:

```bash
ollama pull llama3.1:8b
```

and set `LLM_MODEL=llama3.1:8b` in `.env`. Embeddings can later move to a local sentence-transformers model (`BAAI/bge-small-en-v1.5` or `sentence-transformers/all-MiniLM-L6-v2`) by changing `EMBEDDING_MODEL`. That swap is not required to run the skeleton.

Python 3.11 or newer:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --app-dir backend
```

`http://127.0.0.1:8000/health` returns `{"status": "ok"}`. The probe does not call Ollama, so the test passes before any model is pulled:

```bash
pytest
```

Leave Azure variables unset. They are commented in `.env.example` and are only for the fine-tuning experiment or the demo.

## Roadmap to 6 December 2026

| Dates | Focus |
| --- | --- |
| 14–18 Oct | Skeleton, architecture, Ollama decision |
| 19–25 Oct | Intent Builder and Preferences JSON |
| 26 Oct–1 Nov | PDF ingest for CV and LinkedIn exports, LEHO sample loader |
| 2–8 Nov | Read-only GitHub MCP and the Skill Passport |
| 9–15 Nov | Embeddings and Chroma |
| 16–22 Nov | Curated Belgian dataset and the Search Agent |
| 23–29 Nov | Weighted match, LLM rerank, skill gaps |
| 30 Nov–6 Dec | Application Agent, guardrails, dashboard contract, evaluation, MVP |

## Evaluation

Details live in [evaluation/README.md](evaluation/README.md).

- **Matching.** Keyword vs embeddings vs the full system. Precision@K and NDCG on synthetic profiles with human labels.
- **Grounding.** Unsupported-claim rate on application text with RAG and without RAG.
- **Guardrails.** Prompt-injection suite: direct hijacks, poisoned retrievals, and tool-argument attacks.
- **End to end.** One task from wizard answers to a dashboard row and a grounded email.

## Team

Aghasalim Mustafazada and Rafael Aldaz. Third year, Howest.

## Safety and privacy

- InternAgent does not scrape LinkedIn. A student uploads their own PDF export.
- The app does not collect passwords or LMS credentials. LEHO data arrives as an export the student provides.
- GitHub access is the official MCP server in read-only mode. A token, if the student creates one, stays in local MCP config and is never committed. See [mcp_servers/README.md](mcp_servers/README.md).
- Files under `data/profiles/` and `data/leho_samples/` are gitignored. Do not commit CVs, exports, or tokens.
- External text is wrapped as data. `input_guard`, `retrieval_guard`, `tool_guard`, and `output_guard` are required, not optional polish.
- The Application Agent may not claim a skill, project, or grade that the passport does not support.
- Model calls go through `app/llm/client.py`. The default provider is local Ollama. No paid OpenAI key belongs in this project.
