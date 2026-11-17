# Data

No personal data is committed.

| Path | What belongs here | In git? |
| --- | --- | --- |
| `internships/` | Curated public Belgian internship postings (later) | Yes, once the dataset exists. No student records. |
| `leho_samples/` | Any real LEHO export a developer tries locally | No. `.gitkeep` only. The demo uses fictional mock data on the LEHO server (`LEHO_MODE=mock`), not this folder. |
| `profiles/` | CV and LinkedIn PDF uploads | No. `.gitkeep` only. |

`.gitignore` blocks files dropped into `profiles/` and `leho_samples/`. Do not force-add them.
