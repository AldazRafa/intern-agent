import type { Application, ApplicationStatus, RankedPosting } from "../../types.ts"
import { postingLink } from "../matches/score.ts"

/** The pipeline, in order. Rejected can follow any step. */
export const STATUSES: ApplicationStatus[] = ["saved", "applied", "interview", "offer", "rejected"]

export function statusLabel(status: ApplicationStatus): string {
  return status[0].toUpperCase() + status.slice(1)
}

/** How many postings are at each step. */
export function pipeline(rows: Application[]): Record<ApplicationStatus, number> {
  const counts = Object.fromEntries(STATUSES.map((status) => [status, 0])) as Record<ApplicationStatus, number>
  for (const row of rows) counts[row.status] += 1
  return counts
}

export function rowName(row: Pick<Application, "title" | "company" | "internship_id">): string {
  if (!row.title) return row.internship_id
  return row.company ? `${row.title} at ${row.company}` : row.title
}

/** The question the student answers before anything is saved. */
export function confirmText(row: Pick<Application, "title" | "company" | "internship_id">, from: ApplicationStatus | null, to: ApplicationStatus): string {
  const name = rowName(row)
  if (from === null) return `Save ${name} to your tracker as ${statusLabel(to)}?`
  return `Move ${name} from ${statusLabel(from)} to ${statusLabel(to)}?`
}

/** A new tracker row from a match card. Only a safe http(s) link is kept. */
export function fromMatch(match: RankedPosting): Omit<Application, "updated"> {
  return {
    internship_id: match.id,
    status: "saved",
    title: match.title,
    company: match.company,
    city: match.city,
    url: postingLink(match) ?? "",
  }
}
