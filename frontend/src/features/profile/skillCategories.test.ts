import assert from "node:assert/strict"
import { test } from "node:test"
import type { SkillEvidence } from "../../types.ts"
import { groupByCategory, skillCategory } from "./skillCategories.ts"

const skill = (name: string): SkillEvidence => ({
  name,
  level: null,
  sources: [{ kind: "cv", label: "cv", locator: "cv", excerpt: name }],
})

test("known names land in their category, including a different case", () => {
  assert.equal(skillCategory("Python"), "languages")
  assert.equal(skillCategory("c#"), "languages")
  assert.equal(skillCategory("sql"), "languages")
  assert.equal(skillCategory("React"), "frameworks")
  assert.equal(skillCategory(".NET"), "frameworks")
  assert.equal(skillCategory("PyTorch"), "frameworks")
  assert.equal(skillCategory("Azure"), "cloud")
  assert.equal(skillCategory("Docker"), "cloud")
  assert.equal(skillCategory("Linux"), "cloud")
  assert.equal(skillCategory("Spanish"), "spoken")
  assert.equal(skillCategory("English"), "spoken")
})

test("an unknown skill is Other", () => {
  assert.equal(skillCategory("Flower arranging"), "other")
  assert.equal(skillCategory("git flow"), "other")
})

test("groups keep the category order and drop empty ones", () => {
  const groups = groupByCategory([
    skill("Flower arranging"),
    skill("Docker"),
    skill("python"),
    skill("React"),
  ])
  assert.deepEqual(groups.map((group) => group.id), ["languages", "frameworks", "cloud", "other"])
  assert.deepEqual(groups[0].skills.map((item) => item.name), ["python"])
  assert.equal(groups.at(-1)?.label, "Other")
})
