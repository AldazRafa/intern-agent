# Datasheet: data/jobs/postings.json

Generated on 2026-11-24. Do not edit by hand; re-run the script.

## Source
- Two official job APIs, country `be`, fetched by `scripts/fetch_jobs.py` and cleaned by
  `backend/app/data/clean_vacancies.py` (#31): the Adzuna Jobs API and the Jooble API. The same
  26 queries (level word + role word) go to both, in pages of 50.
- Budgets: a new Adzuna key gets 25 test calls in total; a free Jooble key gets 100 requests a day.
- No scraping. LinkedIn and Indeed are not used (their terms forbid scraping).
- Raw API pages are cached in `data/jobs/raw/be/` (gitignored); re-running the script uses the cache.
- Licence / terms: postings belong to the employers and are served by Adzuna and Jooble under their API
  terms. Adzuna asks API users to credit it ("Jobs by Adzuna", with a link); the dashboard should show
  that. Each `url` goes to the ad on the source's own site. We use the text only for this student
  project's matching and evaluation.
- Personal data: only public posting fields are kept (no recruiter fields). E-mails and phone numbers in
  the text are replaced by placeholders.

## Known biases and limits
- Both APIs return a snippet of each ad (Adzuna about 500 characters, Jooble about 300), not the full
  text. Snippets are kept and flagged `description_complete: false`, so matching knows the text is
  partial. The `url` links to the full ad. Skills that are only in the full ad are missed.
- Coverage is whatever the two aggregators have for Belgium: larger employers, job boards and agencies
  are over-represented, small Howest partner companies may be missing. The same ad can reach us through
  both; duplicates are removed by URL and by (title, company).
- Level comes from the title (intern / working student / junior / medior / senior), then the first part
  of the text. Adzuna postings fall back to the level of the query that found them; Jooble postings do
  not, because Jooble matches loosely. Medior and senior roles are dropped.
- Language detection and the city list are rules, not perfect. Skills come from a fixed vocabulary
  (`data/internships/skills_vocabulary.json`), so skills outside it are missed.

## Counts per step
| Step | Postings |
|---|---|
| raw results: Adzuna 521, Jooble 3751 | 4272 |
| 0. non-empty title and text | 4272 |
| 1. after dedupe (URL + fuzzy title/company) | 2211 |
| 2. language en / nl / fr | 2210 |
| 3. Belgium, Netherlands or remote-EU | 2210 |
| 4. cut descriptions kept and flagged (2206) | 2210 |
| 5. e-mails and phone numbers removed | 2210 |
| 6. mapped to Internship schema | 2210 |
| 7. tech skill in the text or tech role in the title | 901 |
| 8. intern, working student or junior | 252 |

## Language
| Language | Postings |
|---|---|
| en | 167 |
| nl | 68 |
| fr | 17 |

## Type and level
| Type / level | Postings |
|---|---|
| internship / intern | 124 |
| junior / junior | 123 |
| internship / working_student | 5 |

## Country / region
| Region | Postings |
|---|---|
| BE / Belgium | 130 |
| BE / Flanders | 73 |
| BE / Brussels | 43 |
| BE / Wallonia | 6 |

## City
| City | Postings |
|---|---|
| België | 69 |
| Brussel | 34 |
| Gent | 18 |
| Leuven | 14 |
| Antwerpen | 13 |
| Mechelen | 7 |
| Zaventem | 6 |
| Anderlecht | 4 |
| Kortrijk | 4 |
| télétravail | 4 |
| Liège | 4 |
| Merelbeke | 3 |
| Machelen | 3 |
| Mont-Saint-Guibert | 3 |
| Beerse | 3 |
| Waregem | 3 |
| Diepenbeek | 3 |
| Roosdaal | 2 |
| Elsene | 2 |
| Bergen | 2 |
| Grand-Rosière-Hottomont | 2 |
| Hasselt | 2 |
| Diegem | 2 |
| Zedelgem | 2 |
| Ramillies | 1 |
| Steenokkerzeel | 1 |
| Aalter | 1 |
| Helecine | 1 |
| Doornik | 1 |
| Hooglede | 1 |
| Sint-Pieters-Woluwe | 1 |
| Ottignies-Louvain-la-Neuve | 1 |
| Sint-Joost-ten-Node | 1 |
| Temse | 1 |
| Limburg (Provincie) | 1 |
| Oudergem | 1 |
| Vorst | 1 |
| Heuvelland | 1 |
| Knokke-Heist | 1 |
| Geel | 1 |
| Région Bruxelles-Capitale | 1 |
| Mons | 1 |
| Nivelles | 1 |
| Ottignies-Louvain-la-Neuve (commune) | 1 |
| Ixelles | 1 |
| Oostakker | 1 |
| L'Europe | 1 |
| Watermael-Boitsfort | 1 |
| Tielt | 1 |
| Namur | 1 |
| Saint-Gilles | 1 |
| Ravels | 1 |
| Province de Luxembourg | 1 |
| Neder-Over-Heembeek | 1 |
| Saint-Josse-ten-Noode | 1 |
| Woluwe-Saint-Lambert | 1 |
| Grand-Bigard | 1 |
| Genk | 1 |
| Région Flamande | 1 |
| Herentals | 1 |
| Hoeselt | 1 |
| Province de Limbourg | 1 |
| Fleurus | 1 |
| Lummen | 1 |
| Kontich | 1 |
| Staden | 1 |
| Berendrecht-Zandvliet-Lillo | 1 |

## Domain (from the skill vocabulary)
| Domain | Postings |
|---|---|
| software | 73 |
| data | 67 |
| ai_ml | 42 |
| cloud_devops | 31 |
| creative_xr | 24 |
| web | 9 |
| embedded | 6 |

## Postings kept per source
| Source | Postings |
|---|---|
| jooble | 128 |
| adzuna | 124 |

## Raw results per query
| Query | Adzuna | Jooble |
|---|---|---|
| internship | 100 | 150 |
| intern developer | 13 | 150 |
| intern data | 19 | 150 |
| stage developer | 65 | 150 |
| stage data | 39 | 150 |
| stage informatica | 3 | 150 |
| stage informatique | 3 | 150 |
| stagiair | 50 | 150 |
| afstudeerstage | 16 | 1 |
| jobstudent IT | 7 | 150 |
| junior developer | 81 | 150 |
| junior software engineer | 5 | 150 |
| junior python | 2 | 150 |
| junior data | 50 | 150 |
| junior data analyst | 6 | 150 |
| junior AI | 50 | 150 |
| junior machine learning | 0 | 150 |
| junior web developer | 0 | 150 |
| junior frontend | 2 | 150 |
| junior cloud | 4 | 150 |
| junior devops | 6 | 150 |
| junior UX designer | 0 | 150 |
| junior game developer | 0 | 150 |
| junior embedded | 0 | 150 |
| graduate IT | 0 | 150 |
| starter IT | 0 | 150 |
