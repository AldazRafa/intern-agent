import type { GuardEvent, SkillEvidence } from "../../types.ts"

export type Level = NonNullable<SkillEvidence["level"]> | "unstated"

export const LEVELS: { id: Level; label: string }[] = [
  { id: "advanced", label: "Advanced" },
  { id: "intermediate", label: "Intermediate" },
  { id: "beginner", label: "Beginner" },
  { id: "unstated", label: "Level not stated" },
]

/** Skills per level, strongest first. Levels with no skill are left out. */
export function groupByLevel(skills: SkillEvidence[]): { id: Level; label: string; skills: SkillEvidence[] }[] {
  return LEVELS.map((level) => ({
    ...level,
    skills: skills.filter((skill) => (skill.level ?? "unstated") === level.id),
  })).filter((group) => group.skills.length > 0)
}

const MISSING_SECTION = /: no \w+ section in the CV$/

/** Claims the model made that code could not find in the CV. A missing CV section is not a claim. */
export function droppedClaims(events: GuardEvent[]): string[] {
  return events
    .filter((event) => event.layer === "evidence" && event.verdict === "block")
    .map((event) => event.detail)
    .filter((detail) => !MISSING_SECTION.test(detail))
}

/** Lines the ingestion scan took out because they read like instructions. */
export function removedLineCount(events: GuardEvent[]): number {
  return events.filter((event) => event.layer === "ingestion" && event.verdict === "flag").length
}

export function inputBlocked(events: GuardEvent[]): boolean {
  return events.some((event) => event.layer === "input" && event.verdict === "block")
}

export function sectionsUnavailable(events: GuardEvent[]): boolean {
  return events.some((event) => event.layer === "evidence" && event.detail === "sections unavailable")
}

export function acceptedFile(name: string): boolean {
  return /\.(pdf|txt)$/i.test(name)
}
