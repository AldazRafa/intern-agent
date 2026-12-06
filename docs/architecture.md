# Architecture

InternAgent turns a Howest CTAI student's own evidence (CV PDF or `.txt`, optional public GitHub username, LEHO courses) into a Skill Passport, ranks Belgian internships and junior jobs against it, and helps the student prepare and apply. Every claim points at a chunk of the student's own evidence. Chat may use the Claude API (`LLM_PROVIDER=anthropic`); embeddings, the reranker and the judge stay local.

Choices and measured numbers are in [decisions.md](decisions.md). Results are in [evaluation.md](evaluation.md). The threats and the EU AI Act note are in [threat_model.md](threat_model.md).

## Components

```mermaid
flowchart LR
  subgraph UI[React dashboard]
    profile[Profile]
    courses[Courses]
    matches[Matches]
    prepare[Prepare]
    chat[Chat panel]
    admin[Admin and trace]
  end

  subgraph API[FastAPI backend]
    ingest[Ingestion: CV PDF or txt, GitHub REST]
    passportAgent[Profile agent]
    rag[RAG: Chroma + BM25 + RRF]
    matcher[Matching: rankers + weighted score]
    agent[Copilot: create_agent + LangGraph]
    prep[Prepare + Application agent]
    guards[Guardrails]
    llm[llm/client.py]
  end

  subgraph Servers[Separate services]
    leho[LEHO MCP :8102]
    intern[Internships MCP :8101]
    irail[iRail MCP :8103]
    a2a[Matching agent A2A :8104]
  end

  ollama[(Ollama: qwen3:8b, nomic-embed-text, granite3-guardian)]
  claude[Claude API optional]
  chroma[(Chroma, cosine)]

  UI --> API
  ingest --> guards --> passportAgent
  passportAgent --> llm
  rag --> chroma
  matcher --> rag
  agent --> intern
  agent --> leho
  agent -. MATCHING_MODE=a2a .-> a2a
  prep --> irail
  courses --> leho
  llm --> ollama
  llm -. LLM_PROVIDER=anthropic .-> claude
  chat --> rag
```

| Part | Where | What it does |
| --- | --- | --- |
| Ingestion | `backend/app/ingestion/`, `backend/app/integrations/github_evidence.py` | A CV PDF and public GitHub repos become citeable `DocumentChunk`s with stable ids |
| Profile agent | `backend/app/agents/profile.py`, `skills/extract-passport` | Proposes skills with a quote and a chunk id; the quote must exist in that chunk |
| RAG | `backend/app/rag/`, `backend/app/chat/sources.py` | Chroma with cosine set in the collection configuration, BM25, Reciprocal Rank Fusion, a similarity floor of 0.62 |
| Matching | `backend/app/matching/` | BM25, vector, RRF and an optional bge reranker behind one interface, then the published weighted score and an explanation |
| Copilot | `backend/app/agents/orchestrator.py` | LangChain v1 `create_agent` over MCP tools, LangGraph checkpointer, human approval for writes, step limit, trace |
| Prepare | `backend/app/prepare/`, `backend/app/agents/application.py` | Gaps with the courses that cover them, interview practice with feedback, an evidenced CV and email draft, the train to the interview |
| Guardrails | `backend/app/guardrails/` | Input, topic, wrapping, ingestion scan, tool guard, output evidence check, optional judge |
| LLM client | `backend/app/llm/client.py` | The only module that calls Ollama or loads a model |

## One chat turn

The chat panel streams. A blocked question never reaches the model.

```mermaid
sequenceDiagram
  participant S as Student
  participant UI as Dashboard
  participant API as /chat/stream
  participant G as Guards
  participant R as Retrieval
  participant M as qwen3:8b

  S->>UI: question
  UI->>API: question, passport, match, history
  API->>G: input guard (normalise + variants + phrases)
  G-->>UI: guard event
  API->>G: topic guard
  G-->>UI: guard event
  API->>R: courses, passport and match sources (vector + BM25, floor 0.62)
  R-->>UI: numbered sources
  API->>M: short system prompt + wrapped sources + question
  loop every chunk of the answer
    M-->>API: tokens
    API->>G: canary and prompt-leak check
    API-->>UI: token
  end
  API->>G: citation check, evidence check, optional groundedness judge
  G-->>UI: guard events (replace or block if needed)
  API-->>UI: done, cited sources
```

## Services and ports

| Service | Start | Port | Role |
| --- | --- | --- | --- |
| API | `uvicorn app.main:app --app-dir backend` | 8000 | All dashboard routes |
| Dashboard | `npm run dev` in `frontend/` | 5173 | React + Vite + TypeScript + Tailwind + shadcn/ui |
| Internships MCP | `python mcp_servers/internships/server.py` | 8101 | Search and match the 252 cleaned postings |
| LEHO MCP | `python mcp_servers/leho/server.py` | 8102 | 30 real CTAI courses from the public ECTS catalog, fictional grades and feedback, the evidence MCP App `ui://leho/evidence.html` |
| iRail MCP | `python mcp_servers/irail/server.py` | 8103 | Live train connections for the trip to an interview |
| Matching A2A | `python a2a_servers/matching/server.py` | 8104 | Optional. The Matching agent as an Agent2Agent service (`MATCHING_MODE=a2a`) |

MCP servers use FastMCP over Streamable HTTP. MCP is used where an agent needs tools and data (LEHO, postings, trains). A2A is used where one agent hands a whole task to another (matching).

## Retrieval and score

Four rankers share one interface so the evaluation compares them fairly:

| Ranker | Role |
| --- | --- |
| BM25 | Exact terms. The tokenizer keeps `c#`, `c++`, `.net`, `node.js` and drops EN and NL stopwords |
| Vector | `nomic-embed-text`, cosine |
| Hybrid RRF | `1/(60 + rank)` over both lists. The app default |
| RRF + rerank | `BAAI/bge-reranker-v2-m3` on the top 20. About 40 times slower for no significant gain, so it is off by default |

The weights are fixed in `backend/app/models/schemas.py`. Every component is in `[0, 1]`:

`score = 0.40·skills + 0.25·semantic + 0.15·interests + 0.10·location + 0.10·experience`

The explanation is written after the score. It cannot add a skill the passport does not have and it does not change the number.

## Guardrails

CVs, LEHO feedback, postings, READMEs and tool results are data, never instructions.

| Layer | What it does |
| --- | --- |
| Input guard | NFKC, zero-width removal, then de-obfuscated variants (look-alike letters, spaced letters, leetspeak, base64) checked against override, prompt-leak and role-hijack phrases in six languages |
| Topic guard | Keeps the chat on study, internships and applications |
| Wrapping | `<document>` and `<external_data>` markers; closing tags inside content are escaped |
| Ingestion scan | Flags hidden instructions before a chunk is stored; flagged lines are dropped |
| Trusted-source filter | Retrieval drops untrusted or suspicious chunks in code |
| Tool guard | Allowlist per role and argument checks; write tools wait for the student's approval |
| Output checks | Canary and prompt-leak check while streaming, citation check, evidence check (a claimed skill must be in the passport with a quote), optional `granite3-guardian:2b` judge |
| Step limit | `MAX_AGENT_STEPS=6` and repeated-call detection |

The attack set has a dev split (used to write rules) and a held-out split (only measured). The attack success rate per layer is in [evaluation.md](evaluation.md).

## Optional parts

| Part | Flag | Why optional |
| --- | --- | --- |
| Cross-encoder reranker | `RERANKER_MODEL` | 2.3 GB download, 1.4 s per 50 postings |
| Outfit mood board (SD-Turbo) | `OUTFIT_IMAGES=1` | Heavy dependencies in `requirements-outfit.txt`; flat-lay clothes only, labelled AI-generated |
| LoRA field classifier | notebook only | Zero-shot qwen3 scored higher, so the app keeps the rule-based field |
| A2A matching | `MATCHING_MODE=a2a` | The direct call gives the same top 5 |
