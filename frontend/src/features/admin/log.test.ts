import assert from "node:assert/strict"
import { test } from "node:test"
import { appendEvents, MAX_LOG, type LoggedGuardEvent } from "./log.ts"

const allow = { layer: "input" as const, verdict: "allow" as const, detail: "ok" }
const block = { layer: "topic" as const, verdict: "block" as const, detail: "off topic" }

test("new events go first and keep the order of their response", () => {
  let log: LoggedGuardEvent[] = appendEvents([], "passport", [allow], 1)
  log = appendEvents(log, "ask", [allow, block], 2)
  assert.deepEqual(
    log.map((event) => `${event.request}:${event.verdict}`),
    ["ask:allow", "ask:block", "passport:allow"],
  )
  assert.equal(new Set(log.map((event) => event.id)).size, 3)
})

test("the log is capped", () => {
  let log: LoggedGuardEvent[] = []
  for (let at = 0; at < MAX_LOG + 10; at++) log = appendEvents(log, "ask", [allow], at)
  assert.equal(log.length, MAX_LOG)
  assert.equal(log[0].at, MAX_LOG + 9)
})
