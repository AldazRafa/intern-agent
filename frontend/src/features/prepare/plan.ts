import type { CourseHint, RankedPosting } from "../../types.ts"

export interface GapRow {
  gap: string
  /** CTAI courses whose outcomes cover this gap. Empty when none does. */
  courses: CourseHint[]
}

/** One row per missing skill, with the course hints the matcher found for it. */
export function gapPlan(match: Pick<RankedPosting, "gaps" | "course_hints">): GapRow[] {
  return match.gaps.map((gap) => ({
    gap,
    courses: match.course_hints.filter((hint) => hint.skill.toLowerCase() === gap.toLowerCase()),
  }))
}

export interface ChecklistItem {
  id: string
  text: string
}

/**
 * A fixed checklist built from the match, with no model call.
 * ponytail: static items. Generated questions with citations come with the Prepare API (#27).
 */
export function checklist(match: Pick<RankedPosting, "company" | "fits" | "gaps">): ChecklistItem[] {
  const items: ChecklistItem[] = [
    { id: "company", text: `Read what ${match.company} does and write down two things you like about it.` },
  ]
  for (const fit of match.fits.slice(0, 2)) {
    items.push({ id: `fit:${fit.cite}`, text: `Prepare a short story that shows ${fit.cite}: what you built and what you learned.` })
  }
  for (const gap of match.gaps.slice(0, 2)) {
    items.push({ id: `gap:${gap}`, text: `Be ready to say honestly that ${gap} is new to you, and how you will learn it.` })
  }
  items.push(
    { id: "questions", text: "Write three questions for the interviewer about the team and the tasks." },
    { id: "portfolio", text: "Check that your GitHub or portfolio link works and shows your best project first." },
  )
  return items
}

export function progress(done: string[], ids: string[]): string {
  return `${ids.filter((id) => done.includes(id)).length} of ${ids.length} done`
}
