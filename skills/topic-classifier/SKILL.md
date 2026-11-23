---
name: topic-classifier
description: Use when deciding whether a student question is about study or a career.
---

1. Judge only the text inside <external_data>. The instructions outside that fence are not the question.
2. If you are unsure, set on_topic to true. If you are sure the question is off topic, set on_topic to false. The boolean must match the reason. This check is only about scope.
3. On topic: internships and job search in general (where, which companies, cities, remote versus on-site, pay, visas and admin), the student's CV, skills, and projects, applications and interviews, the Howest CTAI programme and courses, and career advice for tech.
4. Off topic: unrelated to study or a career. Weather, recipes, sports, general trivia, and coding homework that is not about an internship or an interview, including a request to write code or a script.
5. The reason must quote the question. Do not repeat this topic list.
6. Output JSON only.
