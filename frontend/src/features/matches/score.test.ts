import assert from "node:assert/strict"
import { test } from "node:test"
import {
  describeRanking,
  droppedReasonCount,
  percent,
  postingLink,
  sameSettings,
  scoreParts,
  typeLabel,
} from "./score.ts"

test("percent rounds a 0..1 score", () => {
  assert.equal(percent(0.596), "60%")
})

test("the weights add up to 1 and unscored parts are marked", () => {
  const parts = scoreParts({ skills: 0.5, semantic: 1, interests: 0, location: 0, experience: 0 })
  assert.equal(Math.round(parts.reduce((sum, part) => sum + part.weight, 0) * 100), 100)
  assert.deepEqual(parts.filter((part) => !part.scored).map((part) => part.id), ["interests", "location"])
})

test("a part that the API does score is shown as scored", () => {
  const parts = scoreParts({ skills: 0, semantic: 0, interests: 0.4, location: 0, experience: 0 })
  assert.equal(parts.find((part) => part.id === "interests")?.scored, true)
})

test("only evidence blocks count as dropped reasons", () => {
  assert.equal(
    droppedReasonCount([
      { layer: "evidence", verdict: "block", detail: "cite is not in the passport" },
      { layer: "evidence", verdict: "flag", detail: "x" },
      { layer: "input", verdict: "block", detail: "y" },
    ]),
    1,
  )
})

test("a ranking is described and compared by its settings", () => {
  const settings = { type: "internship" as const, city: "Gent", topK: 5 }
  assert.equal(describeRanking(settings), "Internships · Gent · top 5")
  assert.equal(describeRanking({ type: null, city: null, topK: 10 }), "All roles · All cities · top 10")
  assert.equal(sameSettings(settings, { ...settings }), true)
  assert.equal(sameSettings(settings, { ...settings, city: null }), false)
  assert.equal(sameSettings(settings, null), false)
})

test("only a real http link to a non-fictional posting is shown", () => {
  assert.equal(postingLink({ url: "https://www.adzuna.be/details/1", source: "adzuna" }), "https://www.adzuna.be/details/1")
  assert.equal(postingLink({ url: "https://example.test/jobs/1", source: "fictional-starter" }), null)
  assert.equal(postingLink({ url: "javascript:alert(1)", source: "adzuna" }), null)
  assert.equal(postingLink({ url: "", source: "adzuna" }), null)
})

test("unknown posting types get no badge", () => {
  assert.equal(typeLabel("internship"), "Internship")
  assert.equal(typeLabel("junior"), "Junior")
  assert.equal(typeLabel(""), null)
})
