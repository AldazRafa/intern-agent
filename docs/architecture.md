# Architecture

InternAgent turns a Howest student's own evidence into a ranked internship list and, after the interim, a grounded application. Chat, embeddings, and the output judge run on local Ollama models. There is no paid API.

The interim defence is Wed 25 Nov 2026. The build order is [issue #29](https://github.com/AldazRafa/intern-agent/issues/29). This document describes the target pipeline. In the repo today, `GET /health` is the only wired route. The other modules are stubs.

## Pipeline

```mermaid
flowchart TD
  student[Student]
  prefs[Role location timing]
  profile[Profile Agent]
  passport[Skill Passport]
  chroma[(Chroma cosine)]
  rank[BM25 plus vector RRF and reranker]
  match[Weighted score and LLM explanation]
  agent[Copilot LangGraph]
  dash[Dashboard]
  apply[Application drafts]

  student --> prefs
  cv[CV or LinkedIn PDF] --> profile
  leho[Mock LEHO MCP] --> profile
  gh[GitHub evidence later] -.-> profile
  profile --> passport
  passport --> chroma
  postings[Curated Belgian postings] --> chroma
  chroma --> rank
  prefs --> match
  passport --> match
  rank --> match
  match --> dash
  match --> agent
  agent --> dash
  agent --> apply
```

Preferences for the interim demo are a small form or JSON (role, location, timing). The onboarding wizard is after the interim. GitHub evidence and application drafts are after the interim. Human approval for write actions is part of the interim copilot.

LEHO defaults to the mock FastMCP server (`LEHO_MODE=mock`) with fictional CTAI courses, outcomes, and grades. `LEHO_MODE=canvas` uses a read-only token from `LEHO_TOKEN`. The mock stays the demo path.

## Retrieval and score

Chunks (CV, LEHO, postings) go into ChromaDB. Cosine distance is set in collection configuration (`hnsw.space = cosine`), not in deprecated metadata. The retriever returns chunk ids and drops chunks flagged suspicious or untrusted. That filter is code, not a prompt line.

Four rankers share one interface, so evaluation can compare them:

| Ranker | Role |
| --- | --- |
| BM25 | Exact terms (`C#`, `SQL`, product names), EN and NL |
| Vector | `nomic-embed-text` baseline; EmbeddingGemma is a comparison run |
| Hybrid RRF | Fuse the two lists with `1/(60 + rank)` |
| Reranker | `BAAI/bge-reranker-v2-m3` on the top of the fused list |

The published weights are fixed in `backend/app/models/schemas.py`. Component scores are in `[0, 1]`:

`score = 0.40·skills + 0.25·semantic + 0.15·interests + 0.10·location + 0.10·experience`

The dashboard shows `score` as a percent. After the weighted score, `qwen3:8b` writes an explanation and the skill gaps, citing passport chunks. The rerank cannot add a skill the passport does not contain, and it does not change the numeric score.

## Guardrails

External text (CV, LEHO feedback, postings, tool results) is data. It is wrapped, scanned at ingestion, and cannot replace the system prompt.

| Layer | What it does |
| --- | --- |
| Input normalisation + EN/NL regex | NFKC, homoglyphs, spacing, base64, leetspeak, then phrase patterns for hijacks in English and Dutch |
| Document wrapping | `<document>` and `<external_data>` markers; closing tags inside content are escaped |
| Ingestion scan | Flag hidden instructions before a chunk is stored |
| Trusted-source filter | Retrieval `where` clause drops untrusted or suspicious chunks |
| Tool guard | Allowlist per role; validate arguments |
| Least privilege | MCP servers are read-only unless a person approves a write |
| Output judge | `granite3-guardian:2b` for harm, jailbreak, and groundedness |
| Evidence check | A claimed skill must exist in the passport |
| Step limit | `MAX_AGENT_STEPS=6`, plus repeated-call detection |

Attack success rate is measured on a held-out set. The dev split is the only split used to write rules.

## Agent and servers

`app.llm.client` is the only module that talks to Ollama.

- Chat: `LLM_MODEL`, working default `qwen3:8b`, with structured output via a JSON schema.
- Embeddings: `EMBEDDING_MODEL`, baseline `nomic-embed-text`.
- Judge: `GUARD_MODEL`, `granite3-guardian:2b`.

The copilot is LangChain v1 `create_agent` plus LangGraph. MCP tools come from two FastMCP servers over Streamable HTTP:

| Server | URL | Interim role |
| --- | --- | --- |
| `mcp_servers/internships` | `http://127.0.0.1:8101/mcp` | Search and match curated Belgian postings |
| `mcp_servers/leho` | `http://127.0.0.1:8102/mcp` | Courses, outcomes, grades for the fictional student |

Write tools pause until the student approves. The dashboard trace shows each model call, tool call, and guard verdict.

The API is FastAPI. The UI is React + Vite + TypeScript + Tailwind + shadcn/ui, with Passport, Matches, Agent trace, Guardrail log, and Metrics.

## Evaluation

On synthetic profiles with two independent labellers:

- Matching: Precision@K, NDCG, and MRR for BM25 vs vector vs hybrid vs the full weighted system.
- Grounding: unsupported-claim rate with verification on and off.
- Guardrails: attack success rate per layer on the held-out set, plus the false-positive rate on benign prompts.
- Agreement: Cohen's kappa between the two labellers.
