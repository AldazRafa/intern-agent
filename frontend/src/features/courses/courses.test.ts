import assert from "node:assert/strict"
import { test } from "node:test"
import type { Course } from "../../types.ts"
import { bySemester, gapsCovered, safeLink } from "./courses.ts"

const course = (id: string, semester: string): Course => ({
  id,
  code: id,
  name: `Course ${id}`,
  year: "1ba",
  semester,
  ects: 6,
  content: "",
  source_url: "https://bamaflexweb.howest.be/x",
})

test("courses are grouped per semester in order", () => {
  const groups = bySemester([course("a", "2"), course("b", "1"), course("c", "2")])
  assert.deepEqual(
    groups.map((group) => [group.semester, group.courses.map((item) => item.id)]),
    [
      ["1", ["b"]],
      ["2", ["a", "c"]],
    ],
  )
})

test("covered gaps are looked up by course id", () => {
  const hint = (skill: string, id: string) => ({ skill, course_id: id, course_name: "x", outcome_code: "y" })
  assert.deepEqual(gapsCovered([hint("SQL", "a"), hint("SQL", "a"), hint("Docker", "b")], "a"), ["SQL"])
})

test("only http links are shown", () => {
  assert.equal(safeLink("https://bamaflexweb.howest.be/x"), "https://bamaflexweb.howest.be/x")
  assert.equal(safeLink("javascript:alert(1)"), null)
})
