# Decisions

## Decided

### LLM provider

Development uses local open models through [Ollama](https://ollama.com/). There is no paid OpenAI API.

| Setting | Value |
| --- | --- |
| `LLM_PROVIDER` | `ollama` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` |
| `LLM_MODEL` | `qwen2.5:7b` (instruct). `llama3.1:8b` is the other approved chat model. |
| `EMBEDDING_MODEL` | `nomic-embed-text` |

`qwen2.5:7b` is the default because the Matching Agent and the orchestrator need an instruct model that can follow a schema and call tools. Switch to `llama3.1:8b` by changing `LLM_MODEL` and pulling that tag. Both stay local.

Embeddings default to `nomic-embed-text` so chat and vectors share one runtime. A local sentence-transformers model such as `BAAI/bge-small-en-v1.5` or `sentence-transformers/all-MiniLM-L6-v2` is an allowed alternative. The swap is `EMBEDDING_MODEL` only. Callers still use `app.llm.client`.

Azure is an optional fallback, not a second default. The course provides a small student credit (about 30 EUR). That budget is reserved for the fine-tuning experiment and the demo. Set `LLM_PROVIDER=azure` only for that work, and keep the key in an untracked `.env`. Week-to-week coding stays on Ollama so a missing Azure key cannot block the pipeline.

`backend/app/llm/client.py` is the only vendor boundary. Agents, RAG, and the Prompt Composer call `complete` and `embed`.

### Also fixed by the brief

- Vector store: Chroma.
- Internship source for the MVP: a curated Belgian dataset. Live search comes later.
- Match weights: 0.40 skills, 0.25 semantic, 0.15 interests, 0.10 location, 0.10 experience, then an LLM rerank with an explanation and skill gaps.
- LinkedIn enters as a PDF the student uploads. The app does not scrape LinkedIn.
- GitHub enters through the official MCP server in read-only mode.

## Open

### Frontend framework

The dashboard is required: internships, match percent, deadline, missing skills, status, and a chat copilot. The framework is not chosen. `frontend/` is a README only, with no Node scaffold, until this is settled. Decide before any UI dependency is added so the repo does not grow a throwaway app.
