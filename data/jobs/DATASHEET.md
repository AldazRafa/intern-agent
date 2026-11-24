# Datasheet: data/jobs/postings.json

Generated on 2026-11-24. Do not edit by hand; re-run the script.

## Source
- Official Adzuna Jobs API, country `be`, fetched by `scripts/fetch_jobs.py` and cleaned by
  `backend/app/data/clean_vacancies.py` (#31). 26 queries (level word + role word), pages of 50,
  at most 25 API calls per run.
- No scraping. LinkedIn and Indeed are not used (their terms forbid scraping).
- Raw API pages are cached in `data/jobs/raw/be/` (gitignored); re-running the script uses the cache.
- Licence / terms: postings belong to the employers and are served by Adzuna under its API terms. Adzuna
  asks API users to credit it ("Jobs by Adzuna", with a link); the dashboard should show that. We keep the
  public URL and use the text only for this student project's matching and evaluation.
- Personal data: only public posting fields are kept (no recruiter fields). E-mails and phone numbers in
  the text are replaced by placeholders.

## Known biases and limits
- Adzuna returns a snippet of each ad (about 500 characters), not the full text. Cut snippets are kept
  and flagged `description_complete: false`, so matching knows the text is partial. The `url` links to
  the full ad. Skills that are only in the full ad are missed.
- Coverage is whatever Adzuna aggregates for Belgium: larger employers and agencies are over-represented,
  small Howest partner companies may be missing.
- Level comes from the title (intern / working student / junior / medior / senior), then the query.
  Medior and senior roles are dropped.
- Language detection and the city list are rules, not perfect. Skills come from a fixed vocabulary
  (`data/internships/skills_vocabulary.json`), so skills outside it are missed.

## Counts per step
| Step | Postings |
|---|---|
| raw postings | 521 |
| 0. non-empty title and text | 521 |
| 1. after dedupe (URL + fuzzy title/company) | 402 |
| 2. language en / nl / fr | 402 |
| 3. Belgium, Netherlands or remote-EU | 402 |
| 4. cut descriptions kept and flagged (398) | 402 |
| 5. e-mails and phone numbers removed | 402 |
| 6. mapped to Internship schema | 402 |
| 7. tech skill in the text or tech role in the title | 159 |
| 8. intern, working student or junior | 127 |

## Language
| Language | Postings |
|---|---|
| en | 98 |
| nl | 25 |
| fr | 4 |

## Type and level
| Type / level | Postings |
|---|---|
| junior / junior | 67 |
| internship / intern | 58 |
| internship / working_student | 2 |

## Country / region
| Region | Postings |
|---|---|
| BE / Belgium | 78 |
| BE / Flanders | 36 |
| BE / Brussels | 13 |

## City
| City | Postings |
|---|---|
| België | 60 |
| Leuven | 9 |
| Antwerpen | 5 |
| Gent | 5 |
| Mechelen | 5 |
| Brussel | 4 |
| Anderlecht | 3 |
| Machelen | 3 |
| Zaventem | 3 |
| Merelbeke | 2 |
| Roosdaal | 2 |
| Elsene | 2 |
| Waregem | 2 |
| Mont-Saint-Guibert | 2 |
| Bergen | 2 |
| Beerse | 2 |
| Ramillies | 1 |
| Steenokkerzeel | 1 |
| Aalter | 1 |
| Helecine | 1 |
| Doornik | 1 |
| Hooglede | 1 |
| Kortrijk | 1 |
| Sint-Pieters-Woluwe | 1 |
| Ottignies-Louvain-la-Neuve | 1 |
| Sint-Joost-ten-Node | 1 |
| Temse | 1 |
| Limburg (Provincie) | 1 |
| Oudergem | 1 |
| Vorst | 1 |
| Heuvelland | 1 |
| Knokke-Heist | 1 |

## Domain (from the skill vocabulary)
| Domain | Postings |
|---|---|
| data | 44 |
| software | 30 |
| ai_ml | 23 |
| cloud_devops | 15 |
| creative_xr | 9 |
| web | 6 |

## Raw results per query
| Query | Results |
|---|---|
| internship | 100 |
| intern developer | 13 |
| intern data | 19 |
| stage developer | 65 |
| stage data | 39 |
| stage informatica | 3 |
| stage informatique | 3 |
| stagiair | 50 |
| afstudeerstage | 16 |
| jobstudent IT | 7 |
| junior developer | 81 |
| junior software engineer | 5 |
| junior python | 2 |
| junior data | 50 |
| junior data analyst | 6 |
| junior AI | 50 |
| junior machine learning | 0 |
| junior web developer | 0 |
| junior frontend | 2 |
| junior cloud | 4 |
| junior devops | 6 |
| junior UX designer | 0 |
| junior game developer | not fetched |
| junior embedded | not fetched |
| graduate IT | not fetched |
| starter IT | not fetched |
