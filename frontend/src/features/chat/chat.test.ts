import assert from "node:assert/strict"
import { test } from "node:test"
import {
  blockedLayer,
  MAX_THREADS,
  settle,
  suggestionsFor,
  threadTitle,
  withThread,
  type ChatThread,
} from "./chat.ts"

const thread = (id: string, status: "pending" | "done" = "done"): ChatThread => ({
  id,
  title: id,
  messages: [{ id: `${id}-a`, role: "assistant", text: "", status, blockedBy: null }],
})

test("a thread title is the first question, cut to one short line", () => {
  assert.equal(threadTitle("  Should I do my\ninternship in Brussels? "), "Should I do my internship in Brussels?")
  assert.equal(threadTitle("x".repeat(80)).length, 48)
})

test("the blocking layer is the first block event", () => {
  assert.equal(
    blockedLayer([
      { layer: "input", verdict: "allow", detail: "ok" },
      { layer: "topic", verdict: "block", detail: "off topic" },
    ]),
    "topic",
  )
  assert.equal(blockedLayer([{ layer: "input", verdict: "allow", detail: "ok" }]), null)
})

test("every step has suggestions and unknown pages fall back", () => {
  for (const path of ["/profile", "/courses", "/matches", "/prepare", "/chat"]) {
    assert.ok(suggestionsFor(path).length >= 2)
  }
})

test("a pending answer is saved as stopped", () => {
  assert.equal(settle([thread("a", "pending")])[0].messages[0].status, "stopped")
  assert.equal(settle([thread("a")])[0].messages[0].status, "done")
})

test("the newest thread is first and old ones are dropped", () => {
  let threads: ChatThread[] = []
  for (let index = 0; index < MAX_THREADS + 5; index++) threads = withThread(threads, thread(`t${index}`))
  assert.equal(threads.length, MAX_THREADS)
  assert.equal(threads[0].id, `t${MAX_THREADS + 4}`)
  assert.equal(withThread(threads, thread("t10")).filter((item) => item.id === "t10").length, 1)
})
