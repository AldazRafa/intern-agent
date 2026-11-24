# Reflection

**Draft. Rafael and Salim each still add their own paragraph at the end.**

Salim had a working prototype before this project (`MustafazadaAghasalim/genaiproject`). We used it as a reference only and rebuilt everything here, step by step, so both of us can explain each line. Each issue had a "keep the idea / avoid" note on the prototype. This page collects what those notes taught us.

## What the prototype got right

- One matching pipeline with interchangeable modes (BM25, vector, hybrid, rerank) and RRF with k = 60.
- A Skill Passport where every skill has a quote from the CV.
- A non-fork filter and a one-line summary per GitHub repo.
- Fast diffusion models (SD-Turbo / LCM) for images.
- A warning when a CV skill has no evidence.

## What we rebuilt, and why

| Prototype | Here | Why |
| --- | --- | --- |
| The whole CV as one blob, pasted into the chat prompt | Page and section chunks with ids, wrapped as untrusted data | Evidence must point at a place, and a CV line must not act as an instruction |
| The repair step accepted any line that named the skill, even "no experience with Docker" | The quote must be in the chunk it names; negations and "learning" do not count | A wrong skill is worse than a missing one |
| A new Ollama client and a hard-coded model per file | One `llm/client.py`, one config | One place to change the model and to test |
| A hand-written agent loop, a 66-line system prompt, the MCP server started per question | `create_agent` + LangGraph, a short system prompt in `skills/`, long-running servers | The course pattern, easier to trace and to guard |
| One MCP server with 19 tools (trains, weather, hotels) | Small servers per topic: LEHO, internships, iRail | Too many tools made the model pick the wrong one |
| Regexes written and evaluated on the same attacks | A dev split for writing rules and a held-out split only for measuring | On new attacks the old rules caught 0 of 10; ours catch 53% of held-out by rules alone |
| One labeller, a pool from retrieval modes only, no significance test | Ten profiles, a pool from every system plus random postings, blind labelling, kappa, bootstrap intervals | Otherwise the evaluation favours the systems that built the pool |
| Per-query min-max normalisation, so the top result always looked like 100% | Published fixed weights, percent of the best possible score | A bad top match should look bad |
| Deprecated `hnsw:space` metadata, a hard-coded folder that crashed at import | Cosine in the collection configuration, ingest that is idempotent | It runs on both laptops |
| No tests, checks that called live APIs | 350+ offline tests and CI on every PR | Reproducible without the internet or Ollama |

## What surprised us

- The quote check is not enough. It proves the quote exists, not that the skill name is what the quote says: "some cloud stuff" became "Cloud computing" (grounding evaluation, 3 of 19 claims).
- Rules overfit fast: 82% on the dev attacks they were written from, 53% on held-out.
- The model alone already refused half of the attacks. The biggest single drop came from treating documents and tool results as data, not from the input regexes.
- Zero-shot qwen3:8b beat a LoRA classifier trained on 150 postings (macro-F1 0.63 vs 0.47), so we did not ship the classifier.
- The cross-encoder reranker is about 40 times slower than RRF for no significant gain on our labels.

## What we would do next

- Require the skill name, or an alias, inside the quote.
- Human labels from both of us for the matching pool (#32), instead of the provisional qwen3 labels.
- Re-run the end-to-end attack evaluation with input guard version 2.

## Rafael

_To write._

## Salim

_To write._
