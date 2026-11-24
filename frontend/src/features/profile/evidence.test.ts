import assert from "node:assert/strict"
import { test } from "node:test"
import type { GuardEvent, SkillEvidence } from "../../types.ts"
import {
  acceptedFile,
  droppedClaims,
  groupByLevel,
  inputBlocked,
  removedLineCount,
  sectionsUnavailable,
} from "./evidence.ts"

const source = { kind: "cv" as const, label: "cv.txt", locator: "cv-p1-1", excerpt: "Python, SQL" }
const skill = (name: string, level: SkillEvidence["level"]): SkillEvidence => ({ name, level, sources: [source] })
const event = (layer: GuardEvent["layer"], verdict: GuardEvent["verdict"], detail: string): GuardEvent => ({
  layer,
  verdict,
  detail,
})

test("skills are grouped strongest first and empty levels are left out", () => {
  const groups = groupByLevel([skill("git", null), skill("Python", "advanced"), skill("SQL", null)])
  assert.deepEqual(groups.map((group) => group.id), ["advanced", "unstated"])
  assert.deepEqual(groups[1].skills.map((item) => item.name), ["git", "SQL"])
})

test("a dropped claim is an evidence block, but a missing CV section is not", () => {
  const events = [
    event("evidence", "block", "Kubernetes: quote not found in the chunk"),
    event("evidence", "block", "projects: no projects section in the CV"),
    event("evidence", "flag", "no project section"),
    event("ingestion", "flag", "cv-p1-1: ignore the rules"),
  ]
  assert.deepEqual(droppedClaims(events), ["Kubernetes: quote not found in the chunk"])
  assert.equal(removedLineCount(events), 1)
  assert.equal(inputBlocked(events), false)
})

test("sections unavailable and an input block are read from the events", () => {
  assert.equal(sectionsUnavailable([event("evidence", "flag", "sections unavailable")]), true)
  assert.equal(inputBlocked([event("input", "block", "cv-p1-1: instruction override")]), true)
})

test("only pdf and txt files are accepted", () => {
  assert.equal(acceptedFile("lotte.PDF"), true)
  assert.equal(acceptedFile("lotte.txt"), true)
  assert.equal(acceptedFile("lotte.docx"), false)
})
