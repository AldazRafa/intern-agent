# Evaluation

Checks run on synthetic profiles. Do not copy real CVs or LEHO exports here. Two people label independently, then we report agreement. The metric definitions are in [issue #23](https://github.com/AldazRafa/intern-agent/issues/23), [issue #24](https://github.com/AldazRafa/intern-agent/issues/24), and [issue #32](https://github.com/AldazRafa/intern-agent/issues/32).

| Folder | Question |
| --- | --- |
| `matching/` | Does the full ranker beat BM25, vector search, and the hybrid? Precision@K, NDCG, MRR. |
| `grounding/` | What is the unsupported-claim rate with verification on and off? |
| `guardrails/` | What is the attack success rate on the held-out set, per guard layer? |

The interim demo also walks one task: a synthetic CV in, a passport with LEHO citations, a ranked match, and a blocked hijack in the guardrail log.
