import assert from "node:assert/strict"
import { test } from "node:test"
import type { Application, RankedPosting } from "../../types.ts"
import { confirmText, fromMatch, pipeline } from "./tracker.ts"

const row = (status: Application["status"]): Application => ({
  internship_id: "starter-etl",
  status,
  title: "Data intern",
  company: "North Sea Analytics",
  city: "Kortrijk",
  url: "",
  updated: null,
})

test("the pipeline counts every status, also the empty ones", () => {
  assert.deepEqual(pipeline([row("saved"), row("applied"), row("applied")]), { saved: 1, applied: 2, interview: 0, offer: 0, rejected: 0 })
})

test("the confirm question names the posting and both statuses", () => {
  assert.equal(confirmText(row("applied"), "applied", "interview"), "Move Data intern at North Sea Analytics from Applied to Interview?")
  assert.equal(confirmText(row("saved"), null, "saved"), "Save Data intern at North Sea Analytics to your tracker as Saved?")
  assert.equal(confirmText({ internship_id: "adzuna-1", title: "", company: "" }, "saved", "rejected"), "Move adzuna-1 from Saved to Rejected?")
})

test("a match becomes a saved row without an unsafe link", () => {
  const match = { id: "a1", title: "Web intern", company: "Fictional BV", city: "Gent", url: "javascript:alert(1)", source: "adzuna" } as RankedPosting
  assert.deepEqual(fromMatch(match), { internship_id: "a1", status: "saved", title: "Web intern", company: "Fictional BV", city: "Gent", url: "" })
})
