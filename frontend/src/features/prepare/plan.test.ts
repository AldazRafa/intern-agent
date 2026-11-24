import assert from "node:assert/strict"
import { test } from "node:test"
import { checklist, gapPlan, progress, stationFor } from "./plan.ts"

const hint = (skill: string, course: string) => ({
  skill,
  course_id: "1",
  course_name: course,
  outcome_code: "PBAMCT001a",
})

test("each gap gets the course hints for that skill and stays a gap without one", () => {
  const rows = gapPlan({ gaps: ["Docker", "ETL"], course_hints: [hint("docker", "Cloud Services"), hint("SQL", "Data")] })
  assert.deepEqual(rows.map((row) => [row.gap, row.courses.map((course) => course.course_name)]), [
    ["Docker", ["Cloud Services"]],
    ["ETL", []],
  ])
})

test("the checklist is built from the match and has stable unique ids", () => {
  const items = checklist({
    company: "Pipe Works",
    fits: [
      { reason: "x", cite: "Python" },
      { reason: "y", cite: "SQL" },
      { reason: "z", cite: "git" },
    ],
    gaps: ["ETL"],
  })
  assert.deepEqual(
    items.map((item) => item.id),
    ["company", "fit:Python", "fit:SQL", "gap:ETL", "questions", "portfolio"],
  )
  assert.match(items[0].text, /Pipe Works/)
})

test("progress counts only items that still exist", () => {
  assert.equal(progress(["company", "gone"], ["company", "questions"]), "1 of 2 done")
})

test("a posting city becomes its main station, other names pass through", () => {
  assert.equal(stationFor("Gent"), "Gent-Sint-Pieters")
  assert.equal(stationFor(" Antwerp "), "Antwerpen-Centraal")
  assert.equal(stationFor("Mechelen"), "Mechelen")
})
