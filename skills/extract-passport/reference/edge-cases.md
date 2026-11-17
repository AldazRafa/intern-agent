# Edge cases for extract-passport

- A vague claim such as "many programming languages" has no verbatim quote. Drop it.
- Name the concrete tool, not an umbrella category. From "Built a Python Flask API" and "React frontend talking to a Python API, with plans stored in PostgreSQL", the skills are Python, Flask, React, and PostgreSQL. They are not Web Development, Database Management, API Development, or Programming Languages.
- Spoken languages are not skills. "Dutch and English" does not become a skill named Languages or Dutch.
- A skill that is only a name, with no sentence around it, is kept only when that name appears in the chunk the model cites.
- Dutch text is kept when the quote is copied from the chunk. Do not translate it.
- A chunk with `suspicious=True` is never evidence, even when the quote really is in that chunk.
