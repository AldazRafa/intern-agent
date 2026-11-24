import assert from "node:assert/strict"
import { test } from "node:test"
import { navItems, stepDone } from "./nav.ts"

test("admin is hidden when demo mode is off", () => {
  assert.deepEqual(
    navItems(false).map((item) => item.id),
    ["profile", "courses", "matches", "prepare"],
  )
})

test("admin is listed last when demo mode is on", () => {
  assert.equal(navItems(true).at(-1)?.id, "admin")
})

test("a step is done only when its data exists", () => {
  assert.equal(stepDone("profile", { hasPassport: false, matchCount: 0 }), false)
  assert.equal(stepDone("profile", { hasPassport: true, matchCount: 0 }), true)
  assert.equal(stepDone("matches", { hasPassport: true, matchCount: 3 }), true)
  assert.equal(stepDone("courses", { hasPassport: true, matchCount: 3 }), false)
})
