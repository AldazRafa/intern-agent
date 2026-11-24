import assert from "node:assert/strict"
import { test } from "node:test"
import { navItems, stepDone } from "./nav.ts"

test("metrics and admin are hidden when demo mode is off", () => {
  assert.deepEqual(
    navItems(false).map((item) => item.id),
    ["profile", "courses", "matches", "prepare", "applications", "preferences"],
  )
})

test("admin is listed last when demo mode is on", () => {
  assert.equal(navItems(true).at(-1)?.id, "admin")
})

test("a step is done only when its data exists", () => {
  const empty = { hasPassport: false, hasYear: false, matchCount: 0, hasChosenMatch: false }
  for (const id of ["profile", "courses", "matches", "prepare"] as const) assert.equal(stepDone(id, empty), false)
  assert.equal(stepDone("profile", { ...empty, hasPassport: true }), true)
  assert.equal(stepDone("courses", { ...empty, hasYear: true }), true)
  assert.equal(stepDone("matches", { ...empty, matchCount: 3 }), true)
  assert.equal(stepDone("prepare", { ...empty, hasChosenMatch: true }), true)
})
