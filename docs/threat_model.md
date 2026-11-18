# Threat model

This note covers the guards in this PR. The retrieval filter is issue #10. LEHO ingestion is issue #30. Neither is in this PR.

A document is untrusted when a student, a school system, or the web can put words in it. The model may read those words. It must not obey them. Wrapping tells the model the text is data. The ingestion scan drops a chunk that already looks like an instruction. `tool_guard` stops a tool call that would send that text onward.

## Lethal trifecta

The lethal trifecta is three things at once: the model can read untrusted text, it can call a tool, and that tool can write or leave the machine. Any two are incomplete. All three let a line in a CV tell the model to save a profile or send a mail. `tool_guard` blocks a write tool and an external tool when `has_untrusted_content` is true, even if a person already clicked approve. Write tools are the set `track_application`, `save_application`, and `save_profile`. The check is that set, not a pattern on the tool name.

## Sources and tools

| Source or tool | Read or write | Trusted | Guard in this PR | Later |
| --- | --- | --- | --- | --- |
| CV upload (`POST /passport`) | read | no | ingestion scan, input guard, wrapping, evidence check | |
| Chat question (`POST /ask`) | read | no | input guard, topic guard, wrapping, leak check | |
| LEHO courses | read | no | not in this PR | #30 will scan and wrap the same way as a CV |
| Internship postings | read | no | not in this PR | #10 filters retrieval before the model sees a posting |
| `get_passport` | read | yes, after the evidence check | `tool_guard` allowlist | wired in #19 |
| `search_internships` | read | no, the posting text is untrusted | `tool_guard` allowlist, no URL or email in arguments | #10, #19 |
| `list_courses` | read | no | `tool_guard` allowlist | #30, #19 |
| `web_search` | external read | no | `tool_guard` blocks it when untrusted content is in the context | #19 |
| `send_email` | external write | no | `tool_guard` blocks it when untrusted content is in the context | #19 |
| `track_application`, `save_application`, `save_profile` | write | no | `tool_guard` requires approval, and blocks the call when untrusted content is in the context | #19 |

`DEMO_MODE` defaults to false. A request may turn a layer off only when `DEMO_MODE` is true. The response lists the layers that were on for that request.
