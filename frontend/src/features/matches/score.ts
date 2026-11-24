import type { GuardEvent, RankedPosting, ScoreBreakdown } from "../../types.ts"
import type { RankSettings } from "../../store/session.ts"

/**
 * Cities in data/jobs/starter_postings.json.
 * ponytail: fixed list. Read it from the API once postings come from Adzuna (#4).
 */
export const CITIES = ["Antwerp", "Bruges", "Brussels", "Gent", "Kortrijk", "Leuven"]

export const TOP_K = [5, 10, 20]

export function percent(value: number): string {
  return `${Math.round(value * 100)}%`
}

export interface ScorePart {
  id: keyof ScoreBreakdown
  label: string
  weight: number
  value: number
  /** Interests and location are not computed in matching v1. They are shown as such, not as 0%. */
  scored: boolean
}

// The weights mirror MATCH_WEIGHTS in backend/app/models/schemas.py.
const PARTS: { id: keyof ScoreBreakdown; label: string; weight: number; scored: boolean }[] = [
  { id: "skills", label: "Skills", weight: 0.4, scored: true },
  { id: "semantic", label: "Semantic", weight: 0.25, scored: true },
  { id: "interests", label: "Interests", weight: 0.15, scored: false },
  { id: "location", label: "Location", weight: 0.1, scored: false },
  { id: "experience", label: "Experience", weight: 0.1, scored: true },
]

export function scoreParts(breakdown: ScoreBreakdown): ScorePart[] {
  return PARTS.map((part) => ({
    ...part,
    value: breakdown[part.id],
    scored: part.scored || breakdown[part.id] > 0,
  }))
}

/** Reasons the model gave that code dropped because they did not cite the passport. */
export function droppedReasonCount(events: GuardEvent[]): number {
  return events.filter((event) => event.layer === "evidence" && event.verdict === "block").length
}

export function describeRanking(settings: RankSettings): string {
  const type = settings.type === "internship" ? "Internships" : settings.type === "junior" ? "Junior roles" : "All roles"
  return `${type} · ${settings.city ?? "All cities"} · top ${settings.topK}`
}

export function sameSettings(a: RankSettings, b: RankSettings | null): boolean {
  return b !== null && a.type === b.type && a.city === b.city && a.topK === b.topK
}

export function findMatch(matches: RankedPosting[], id: string | null): RankedPosting | null {
  return matches.find((match) => match.id === id) ?? null
}

/** A posting link is shown only for a real http(s) address. The url comes from a job site, so it is untrusted. */
export function postingLink(match: Pick<RankedPosting, "url" | "source">): string | null {
  if (match.source.startsWith("fictional")) return null
  return /^https?:\/\//i.test(match.url) ? match.url : null
}

export function typeLabel(type: string): string | null {
  if (type === "internship") return "Internship"
  if (type === "junior") return "Junior"
  return null
}
