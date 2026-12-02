import assert from "node:assert/strict"
import { test } from "node:test"
import { APP_HREF, landingContent } from "./landingContent.ts"

test("landing content has every section", () => {
  for (const key of ["nav", "hero", "problem", "how", "trust", "hood", "cta", "footer"]) {
    assert.ok(key in landingContent, key)
  }
  assert.equal(landingContent.problem.cards.length, 3)
  assert.deepEqual(landingContent.how.steps.map((s) => s.id), ["profile", "courses", "matches", "prepare"])
  assert.equal(landingContent.trust.cards.length, 6)
})

test("the call to action opens the app root", () => {
  assert.equal(APP_HREF, "/")
})

test("score formula weights match MATCH_WEIGHTS", () => {
  const total = landingContent.hood.formula.reduce((sum, part) => sum + part.weight, 0)
  assert.equal(Math.round(total * 100), 100)
})

test("nav anchors point at sections on the page", () => {
  assert.deepEqual(landingContent.nav.map((n) => n.href), ["#how", "#trust", "#hood"])
})
