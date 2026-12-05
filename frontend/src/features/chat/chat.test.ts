import assert from "node:assert/strict"
import { test } from "node:test"
import {
  blockedLayer,
  historyOf,
  citedSources,
  keepKnownCitations,
  MAX_THREADS,
  parseSse,
  rememberStep,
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
  assert.equal(suggestionsFor("/matches", "69%")[0], "Why is this match 69%?")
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

const source = (n: number) => ({ n, kind: "course" as const, id: `course:${n}`, label: `Course ${n}`, excerpt: "", href: null })

test("citation markers that point at no source are removed", () => {
  assert.equal(keepKnownCitations("Loops [1]. Magic [9]. Both [1][2].", [source(1), source(2)]), "Loops [1]. Magic. Both [1][2].")
})

test("only cited sources are listed", () => {
  assert.deepEqual(
    citedSources({ sources: [source(1), source(2), source(3)], cited: [3, 1] }).map((item) => item.n),
    [1, 3],
  )
  assert.deepEqual(citedSources({}), [])
})

test("server-sent events are parsed and a half event waits for the rest", () => {
  const first = parseSse('event: token\ndata: {"text":"Hi"}\n\nevent: done\ndata: {"allow')
  assert.deepEqual(first.events, [{ event: "token", data: { text: "Hi" } }])
  const second = parseSse(`${first.rest}ed":true}\n\n`)
  assert.deepEqual(second.events, [{ event: "done", data: { allowed: true } }])
  assert.equal(second.rest, "")
})

test("answer newlines stay as paragraph breaks, not the two-character \\\\n", () => {
  const text = "First paragraph.\n\nSecond paragraph."
  assert.equal(keepKnownCitations(text, []), text)
  assert.equal(text.includes("\n\n"), true)
  assert.equal(text.includes("\\n"), false)
})

test("history keeps answered pairs only, newest six", () => {
  const msg = (role: "user" | "assistant", text: string, status: "done" | "blocked" = "done") => ({
    id: text,
    role,
    text,
    status,
    blockedBy: null,
  })
  const messages = [
    msg("user", "q1"),
    msg("assistant", "a1"),
    msg("user", "attack"),
    msg("assistant", "", "blocked"),
    ...[2, 3, 4, 5].flatMap((n) => [msg("user", `q${n}`), msg("assistant", `a${n}`)]),
  ]
  const history = historyOf(messages)
  assert.equal(history.length, 6)
  assert.deepEqual(history.map((turn) => turn.text), ["q3", "a3", "q4", "a4", "q5", "a5"])
  assert.ok(!history.some((turn) => turn.text === "attack"))
})

test("a progress label replaces the current step and a repeat does not", () => {
  const first = rememberStep([], "Checking the question…")
  const again = rememberStep(first, "Checking the question…")
  const next = rememberStep(again, "Writing the answer…")
  assert.deepEqual(next, ["Checking the question…", "Writing the answer…"])
  assert.equal(again, first)
})
