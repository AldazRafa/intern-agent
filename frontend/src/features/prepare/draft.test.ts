import assert from "node:assert/strict"
import { test } from "node:test"
import { parseSse } from "../chat/chat.ts"
import { applyDraftEvent, emptyPreview, previewHasRawJson } from "./draftStream.ts"
import type { DraftStreamEvent } from "../../types.ts"

test("draft subject and paragraphs come before the evidence event", () => {
  const chunk =
    'data: {"type":"subject","text":"Hi"}\n\n' +
    'data: {"type":"paragraph_delta","index":0,"text":"Dear team"}\n\n' +
    'data: {"type":"paragraph_done","index":0,"chunk_ids":["cv-p1-2"]}\n\n' +
    'data: {"type":"highlight","text":"Python","chunk_ids":["cv-p1-2"]}\n\n' +
    'data: {"type":"evidence","lines":[{"line":"Python","supported":true,"source":"cv-p1-2"}],"draft":{"cv_highlights":[],"email_subject":"Hi","email_paragraphs":[],"dropped":[],"markdown":""}}\n\n' +
    'data: {"type":"done","timings":{"first_token_ms":12,"total_ms":40,"evidence_ms":3}}\n\n'
  const { events } = parseSse(chunk)
  assert.deepEqual(
    events.map((item) => (item.data as { type: string }).type),
    ["subject", "paragraph_delta", "paragraph_done", "highlight", "evidence", "done"],
  )
})

test("a mid-stream error has no done event", () => {
  const { events } = parseSse('data: {"type":"fallback"}\n\ndata: {"type":"error","message":"cut off"}\n\n')
  assert.deepEqual(
    events.map((item) => (item.data as { type: string }).type),
    ["fallback", "error"],
  )
})

test("awkward streamed fields never look like JSON in the preview", () => {
  const events: DraftStreamEvent[] = [
    { type: "subject", text: 'He said "hi"' },
    { type: "paragraph_delta", index: 0, text: "Dear" },
    { type: "paragraph_delta", index: 0, text: "Dear team" },
    { type: "paragraph_done", index: 0, chunk_ids: ["cv-p1-2"] },
    { type: "highlight", text: "Python", chunk_ids: ["cv-p1-2"] },
  ]
  let preview = emptyPreview()
  for (const event of events) preview = applyDraftEvent(preview, event)
  assert.equal(preview.subject, 'He said "hi"')
  assert.equal(preview.paragraphs[0]?.text, "Dear team")
  assert.deepEqual(preview.paragraphs[0]?.chunk_ids, ["cv-p1-2"])
  assert.equal(preview.highlights[0]?.text, "Python")
  assert.equal(previewHasRawJson(preview), false)
})

test("a fallback event clears the preview", () => {
  let preview = applyDraftEvent(emptyPreview(), { type: "subject", text: "Hi" })
  preview = applyDraftEvent(preview, { type: "fallback" })
  assert.equal(preview.fallback, true)
  assert.equal(preview.subject, "")
  assert.equal(previewHasRawJson(preview), false)
})
