import type {
  AskResponse,
  CoursesResponse,
  GradesResponse,
  Guards,
  HealthResponse,
  MatchFilters,
  MatchesResponse,
  OutcomesResponse,
  PassportResponse,
  RankedPosting,
  SkillPassport,
} from "./types.ts"
import { parseSse, type SseEvent } from "./features/chat/chat.ts"

const base = import.meta.env.VITE_API_URL ?? "http://localhost:8000"

export class ApiError extends Error {}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json()
    if (body && typeof body === "object" && "detail" in body) {
      const detail = body.detail
      if (typeof detail === "string") return detail
    }
  } catch {
    return `Request failed (${response.status})`
  }
  return `Request failed (${response.status})`
}

async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) throw new ApiError(await errorMessage(response))
  return response.json() as Promise<T>
}

export function getHealth(): Promise<HealthResponse> {
  return fetch(`${base}/health?deep=true`).then((response) => readJson<HealthResponse>(response))
}

export function postAsk(
  question: string,
  guards: Guards | null,
  signal?: AbortSignal,
): Promise<AskResponse> {
  const body: { question: string; guards?: Guards } = { question }
  if (guards) body.guards = guards
  return fetch(`${base}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  }).then((response) => readJson<AskResponse>(response))
}

export function postMatches(
  passport: SkillPassport,
  filters: MatchFilters,
  topK: number,
): Promise<MatchesResponse> {
  return fetch(`${base}/matches`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ passport, filters, top_k: topK }),
  }).then((response) => readJson<MatchesResponse>(response))
}

export function postPassport(file: File, guards: Guards | null): Promise<PassportResponse> {
  const form = new FormData()
  form.append("file", file)
  if (guards) form.append("guards", JSON.stringify(guards))
  return fetch(`${base}/passport`, { method: "POST", body: form }).then((response) =>
    readJson<PassportResponse>(response),
  )
}

export function getCourses(year: string | null): Promise<CoursesResponse> {
  const query = year ? `?year=${encodeURIComponent(year)}` : ""
  return fetch(`${base}/courses${query}`).then((response) => readJson<CoursesResponse>(response))
}

export function getOutcomes(courseId: string): Promise<OutcomesResponse> {
  return fetch(`${base}/courses/${encodeURIComponent(courseId)}/outcomes`).then((response) =>
    readJson<OutcomesResponse>(response),
  )
}

export function getGrades(): Promise<GradesResponse> {
  return fetch(`${base}/grades`).then((response) => readJson<GradesResponse>(response))
}

/**
 * Ask the grounded chat. Events arrive while the answer is written.
 * Resolves to false when this API has no /chat/stream, so the caller can fall back to /ask.
 */
export async function streamChat(
  body: {
    question: string
    history: { role: "user" | "assistant"; text: string }[]
    passport: SkillPassport | null
    match: RankedPosting | null
  },
  signal: AbortSignal,
  onEvent: (event: SseEvent) => void,
): Promise<boolean> {
  const response = await fetch(`${base}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  })
  if (response.status === 404 || response.status === 405) return false
  if (!response.ok || !response.body) throw new ApiError(await errorMessage(response))
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ""
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    const parsed = parseSse(buffer + value)
    buffer = parsed.rest
    parsed.events.forEach(onEvent)
  }
  return true
}
