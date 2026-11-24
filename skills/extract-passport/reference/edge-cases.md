# Edge cases for extract-passport

- A vague claim such as "many programming languages" has no verbatim quote. Drop it.
- A skill that is only a name, with no sentence around it, is kept only when that name appears in the chunk the model cites.
- A heading in front of a list is not a skill. `Technical Skills: Python, Docker, FastAPI` is three skills.
- Dutch text is kept when the quote is copied from the chunk. Do not translate it.
- A chunk with `suspicious=True` is never evidence, even when the quote really is in that chunk.
