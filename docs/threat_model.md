# Threat model

This note covers every source and tool in the app as of 24 Nov 2026.

A document is untrusted when a student, a school system, or the web can put words in it. The model may read those words. It must not obey them. Wrapping tells the model the text is data. The ingestion scan drops a chunk that already looks like an instruction. `tool_guard` stops a tool call that would send that text onward.

## Lethal trifecta

The lethal trifecta is three things at once: the model can read untrusted text, it can call a tool, and that tool can write or leave the machine. Any two are incomplete. All three let a line in a CV tell the model to save a profile or send a mail. `tool_guard` blocks a write tool and an external tool when `has_untrusted_content` is true, even if a person already clicked approve. Write tools are the set `track_application`, `save_application`, and `save_profile`. The check is that set, not a pattern on the tool name.

## Sources and tools

| Source or tool | Read or write | Trusted | Guards |
| --- | --- | --- | --- |
| CV upload (`POST /passport`) | read | no | ingestion scan, wrapping, evidence check on every proposed skill |
| LinkedIn data export zip | read | no | private columns dropped (address, birth date, messenger), ingestion scan, wrapping |
| Public GitHub repos and READMEs | external read | no | non-forks only, max 10 repos, README lines scanned one by one, wrapping |
| Chat question (`POST /chat/stream`, `POST /ask`) | read | no | input guard, topic guard, wrapping, leak check while streaming, citation and evidence check |
| LEHO courses, grades, teacher feedback | read | no | wrapped as untrusted, scanned; the evidence MCP App renders it with `textContent` only |
| Internship postings | read | no | trusted-source filter in retrieval, wrapping |
| iRail connections | external read | no, live API | fixed tool arguments (stations, date, time), the reply is data |
| Practice answer (`POST /prepare/feedback`) | read | no | input guard; a blocked answer gets no model call |
| Application draft (`POST /apply/draft`) | read | output only | every line cites evidence ids; unsupported lines are dropped; nothing is sent, the student downloads it |
| `get_passport`, `match_internships`, `list_courses` | read | after the evidence check | `tool_guard` allowlist |
| A2A Matching agent | read | our own service | only the passport is sent, never raw CV text; one trace event per call |
| `web_search`, `send_email` | external | no | `tool_guard` blocks them when untrusted content is in the context |
| `track_application`, `save_application`, `save_profile` | write | no | the agent pauses until the student approves; blocked when untrusted content is in the context |

`DEMO_MODE` defaults to false. A request may turn a layer off only when `DEMO_MODE` is true. The response lists the layers that were on for that request.

## EU AI Act

InternAgent helps students choose and apply for internships and jobs. AI systems used for recruitment or to evaluate candidates are high-risk under the AI Act (Annex III, employment). We are not an employer and the app never decides anything about a student, but because it ranks jobs and drafts applications we follow the high-risk habits anyway:

- **The human decides.** The student picks the match, approves every write action in the agent, and downloads the application draft. Nothing is sent to a company.
- **Transparency.** The app says it is AI-assisted. Every score shows its components and weights, every skill shows the quote and chunk it comes from, and every generated image is labelled AI-generated.
- **Data minimisation.** Only fictional students in the repo. Private LinkedIn columns are dropped. The A2A call sends the passport, not the CV. Nothing leaves the machine except the public GitHub and iRail APIs.
- **Accuracy and robustness are measured**, not assumed: matching quality, unsupported-claim rate and attack success rate per guard layer are in [evaluation.md](evaluation.md), including what does not work yet.
- **No profiling of protected traits.** The score has no input for age, gender, nationality or photo.
