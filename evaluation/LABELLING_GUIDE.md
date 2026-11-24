# Labelling guide (#32)

You judge one fictional student against one posting. Label the fit, not the posting's quality.

| Label | Meaning | Example |
| --- | --- | --- |
| **2** good fit | The student has most of what the posting asks for, and it is in the field they want. They could start next week. | p07 (FastAPI, PostgreSQL, REST, wants back-end) vs "Backend internship: Python, PostgreSQL, REST". |
| **1** partial fit | Some overlap: the field is right but key skills are missing, or the skills fit but the field is not what they want. Worth applying with a learning plan. | p02 (SQL, Power BI, wants data analysis) vs "Data engineering internship: Python, SQL, ETL". |
| **0** no fit | Little or no overlap in skills or field. | p03 (React, wants front-end) vs "Robotics internship: Python, Robotics". |

Rules:

1. Use only what the profile shows: skills with their quotes, projects, experience, and what the student wants. Do not guess extra skills.
2. City counts a little: a posting outside the wished cities lowers a 2 to a 1 only when the fit is otherwise borderline. Belgium is small.
3. Internship and junior are both fine for a 3rd-year student.
4. Do not look at the other person's file before you are both done. Do not discuss single pairs before both are done.
5. A short note helps the later discussion ("good skills, wrong field").

After both are done: `python -m evaluation.agreement`, talk through `labels/disagreements.csv`, and write `labels/final.csv` (`profile_id, posting_id, label, resolved_by`).
