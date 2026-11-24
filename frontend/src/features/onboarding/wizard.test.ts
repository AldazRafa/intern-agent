import assert from "node:assert/strict"
import { test } from "node:test"
import { EMPTY, WIZARD_STEPS, onlyChoices, stepComplete } from "./wizard.ts"

test("a step needs a pick, the last one also a start window", () => {
  assert.equal(stepComplete(EMPTY, 0), false)
  assert.equal(stepComplete({ ...EMPTY, target_roles: ["internship"] }, 0), true)
  const last = WIZARD_STEPS.length - 1
  const languages = { ...EMPTY, languages: ["nl"] }
  assert.equal(stepComplete(languages, last), false)
  assert.equal(stepComplete({ ...languages, start_window: "february" }, last), true)
})

test("values the API does not offer are dropped", () => {
  const choices = { target_roles: ["internship"], domains: ["data"], locations: ["Gent"], languages: ["en"], start_window: ["flexible"] }
  const kept = onlyChoices({ ...EMPTY, domains: ["data", "old"], locations: ["Paris"], start_window: "never" }, choices)
  assert.deepEqual(kept.domains, ["data"])
  assert.deepEqual(kept.locations, [])
  assert.equal(kept.start_window, null)
})
