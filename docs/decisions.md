# Decisions

Record a change here when a shared contract changes (`backend/app/models/schemas.py` or an API shape). The build order is [issue #29](https://github.com/AldazRafa/intern-agent/issues/29).

## Decided

### Local models, no paid APIs

Development uses local open models through [Ollama](https://ollama.com/). There is no paid API and no Azure fallback. CVs stay on the laptop. Fine-tuning, if we do it, uses free local compute or Colab's free tier.

| Setting | Value |
| --- | --- |
| `LLM_PROVIDER` | `ollama` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` |
| `LLM_MODEL` | `qwen3:8b` |
| `EMBEDDING_MODEL` | `nomic-embed-text` |
| `EMBEDDING_COMPARE` | `embeddinggemma` |
| `GUARD_MODEL` | `granite3-guardian:2b` |
| `MAX_AGENT_STEPS` | `6` |
| `LEHO_MODE` | `mock` |
| `LEHO_TOKEN` | empty in git |

`qwen3:8b` is the working default because it supports tool calling and structured output in Ollama. `qwen2.5:7b` and `qwen3.5:9b` are comparison runs only. llama3 and gemma3 do not provide native tool calling in Ollama, so they are not chat defaults.

`nomic-embed-text` is the baseline embedding model. EmbeddingGemma is pulled for the comparison in the matching evaluation. The model we report and keep is the one the benchmark supports. The default tag is the starting point, not the result.

`granite3-guardian:2b` is the output judge only. It is not the chat model.

Model names come from `.env`, so a Windows NVIDIA machine and a Mac with Apple Silicon produce comparable settings. The repo does not assume CUDA.

`backend/app/llm/client.py` is the only module that calls a model. Agents, RAG, and prompts use that client. `complete_structured` sends the Pydantic JSON schema as Ollama `format`, with `temperature` 0 and thinking off, then checks the reply. It retries once.

On 17 Nov 2026, local `qwen3:8b` was given this prompt ten times with `think` off and `temperature` 0: explain the reasoning, then extract `skill`, `level` (`beginner`, `intermediate`, or `advanced`), and `source` (`cv` or `leho`) from "I have used Python in two school projects."

| Call | Valid objects |
| --- | --- |
| `format` set to that schema | 10/10 |
| same prompt, no `format` | 0/10 |

With `format`, every reply was `{"skill": "Python", "level": "beginner", "source": "cv"}`. Without it, every reply was a markdown explanation, and Pydantic rejected it. The schema is what makes the output valid.

### LEHO

We do not have LEHO developer access, and real grades do not belong in the repo. The default is a mock FastMCP server with Canvas-shaped JSON for a fictional student (`LEHO_MODE=mock`). This supersedes the earlier "student uploads an export" server.

`LEHO_MODE=canvas` is optional. It needs `LEHO_TOKEN`, a read-only personal token. The token is never committed and never logged. The mock remains the demo path.

### Retrieval, rank, and the score

- Vector store: ChromaDB. Cosine distance is set with collection configuration (`hnsw.space`), not the deprecated `hnsw:space` metadata key.
- Candidate retrieval: BM25, vector search, reciprocal rank fusion, then `bge-reranker-v2-m3`.
- Published weights, already in `MATCH_WEIGHTS`: 0.40 skills, 0.25 semantic, 0.15 interests, 0.10 location, 0.10 experience. They sum to 1. This document does not change `schemas.py`.
- The LLM rerank adds an explanation and skill gaps. It cites passport chunks and does not change the numeric score.
- Internship source for the interim: a curated Belgian set (at least 30% Dutch) plus a cleaned, frozen snapshot. No scraping.

### Shared schemas

`GuardEvent` and `TraceEvent` are part of the frozen contracts in `backend/app/models/schemas.py` (issue #2).

- `GuardEvent` is one guardrail verdict. `layer` is `input`, `retrieval`, `ingestion`, `tool`, `output`, or `evidence`. `verdict` is `allow`, `block`, or `flag`.
- `TraceEvent` is one copilot step. `kind` is `model`, `tool`, or `guard`.

`SkillEvidence.sources` still requires at least one source. `MATCH_WEIGHTS` is unchanged.

### Agent and MCP

- FastMCP servers over Streamable HTTP, with tools, resources, and prompts. Internships on port 8101, mock LEHO on port 8102.
- Orchestrator: LangChain v1 `create_agent` and LangGraph. Write tools require human approval.
- GitHub as evidence is after the interim, and it is read-only.
- LinkedIn enters as a PDF the student uploads. The app does not scrape LinkedIn. A CSV export parser is after the interim.

### Frontend

The dashboard stack is React + Vite + TypeScript + Tailwind + shadcn/ui. Screens for the interim: Passport, Matches, Agent trace, Guardrail log, Metrics, and a chat panel. `frontend/` stays a placeholder until that app is added. No Streamlit or Gradio.

### Working agreement

One issue per branch (`feat/<issue-number>-short-name`). One PR per issue. The other teammate reviews before merge to `main`. Owner labels are suggestions: either person may take an issue after commenting `I'm on this`. AI agents are allowed when given the issue number. No secrets, no personal data, no paid APIs.

## Open

### Which model wins the benchmark

`qwen3:8b` and `nomic-embed-text` stay in `.env` until the matching evaluation compares the alternatives on our own labels. Switching the default is a decision recorded here, with the metric table.

### Canvas token

`LEHO_MODE=canvas` ships only if a read-only student token is actually allowed. Until then the mock server is the path we demo and test.
