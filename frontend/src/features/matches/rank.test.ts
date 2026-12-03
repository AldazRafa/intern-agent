import assert from "node:assert/strict"
import { test } from "node:test"
import { parseSse } from "../chat/chat.ts"

test("match stream events parse in completion order", () => {
  const chunk =
    'data: {"type":"matches","items":[{"id":"a"}]}\n\n' +
    'data: {"type":"explanation","posting_id":"b","reasons":[],"gaps":[],"course_hints":[]}\n\n' +
    'data: {"type":"explanation_error","posting_id":"c"}\n\n' +
    'data: {"type":"explanation","posting_id":"a","reasons":[{"reason":"Python","cite":"Python"}],"gaps":[],"course_hints":[]}\n\n' +
    'data: {"type":"done","timings":{"cards_s":0.2,"first_explanation_s":0.4,"all_s":1.1}}\n\n'
  const { events } = parseSse(chunk)
  assert.deepEqual(
    events.map((item) => (item.data as { type: string; posting_id?: string }).posting_id ?? (item.data as { type: string }).type),
    ["matches", "b", "c", "a", "done"],
  )
  const last = events.at(-1)?.data as { timings: { cards_s: number } }
  assert.equal(last.timings.cards_s, 0.2)
})

test("the matches event has no explanation yet", () => {
  const { events } = parseSse('data: {"type":"matches","items":[{"id":"a","explanation":null}]}\n\n')
  const payload = events[0]?.data as { items: { explanation: null }[] }
  assert.equal(payload.items[0].explanation, null)
})
