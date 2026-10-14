# Evaluation

Four checks, all runnable without real student records. Synthetic profiles and human labels live in this folder when we create them. Do not copy CVs or LEHO exports here.

| Folder | Question |
| --- | --- |
| `matching/` | Does the full ranker beat keyword search and embeddings alone? |
| `grounding/` | Do CV and email drafts invent skills when retrieval is removed? |
| `guardrails/` | Do injection attempts hijack the system prompt or the tools? |

The course demo also includes one end-to-end task: preferences in, a ranked dashboard row out, and an application whose claims trace back to the Skill Passport.
