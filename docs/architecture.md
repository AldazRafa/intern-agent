# Architecture

InternAgent turns a Howest student's own evidence into a ranked internship list and a grounded application. LEHO is Howest's Canvas LMS. The chat model and the embedding model are local Ollama models. Azure is an optional fallback for fine-tuning and the demo, not the default path.

## Pipeline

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
  guards[Guardrails]
  ollama[Ollama local models]
  azure[Azure fallback optional]

  student --> wizard --> prefs
  cv[CV or LinkedIn PDF upload] --> profile
  gh[GitHub MCP read-only] --> profile
  leho[LEHO MCP] --> profile
  profile --> passport
  passport --> chroma
  dataset[Belgian internship dataset] --> search
  search --> chroma
  prefs --> match
  passport --> match
  chroma --> match
  search --> match
  match --> apply --> dash
  match --> dash
  prefs --> composer
  passport --> composer
  chroma --> composer
  policy[Safety policy] --> composer
  guards --> composer
  composer --> ollama
  ollama -.-> azure
```

## Matching score

Component scores are in `[0, 1]`. The published weights are fixed in `backend/app/models/schemas.py`:

`score = 0.40·skills + 0.25·semantic + 0.15·interests + 0.10·location + 0.10·experience`

The dashboard shows `score` as a percent. After the weighted score, the LLM reranks and writes an explanation that lists skill gaps. The rerank cannot add a skill the passport does not contain.

## Guardrails

| Guard | When it runs | What it stops |
| --- | --- | --- |
| `input_guard` | Student message, before the composer | Prompt injection and system-prompt hijacking |
| `retrieval_guard` | After Chroma, before the composer | External pages that try to act as instructions |
| `tool_guard` | Before any MCP call | Unknown tools, GitHub writes, smuggled instructions |
| `output_guard` | After a draft, before the student sees it | Claims with no Skill Passport evidence |

Retrieved text, tool results, and LEHO exports are data. They never replace the safety policy inside the Prompt Composer.

## Models

`app.llm.client` is the only module that talks to a model runtime.

- Default: Ollama at `OLLAMA_BASE_URL` (usually `http://localhost:11434`).
- Chat: `LLM_MODEL`, default `qwen2.5:7b`. `llama3.1:8b` is the other approved local instruct model.
- Embeddings: `EMBEDDING_MODEL`, default `nomic-embed-text`. A local sentence-transformers bge or MiniLM model is an allowed swap.
- Optional: `LLM_PROVIDER=azure` for the fine-tuning experiment or the demo. Normal development stays on Ollama. There is no paid OpenAI API.

## Modules

- `app/onboarding/intent_builder.py` writes `Preferences`.
- `app/onboarding/prompt_composer.py` assembles preferences, passport, retrieved passages, and the safety policy.
- `app/agents/` holds profile, search, matching, application, and the orchestrator.
- `app/rag/` ingests PDFs, embeds, stores them in Chroma, and retrieves.
- `mcp_servers/leho` and `mcp_servers/internships` are our servers. GitHub uses the official server. See `mcp_servers/README.md`.
