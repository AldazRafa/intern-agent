import type {
  AgentTurn,
  Application,
  ApplicationDraft,
  ApplicationsResponse,
  AskResponse,
  CoursesResponse,
  Guards,
  HealthResponse,
  DraftStreamEvent,
  CourseHint,
  FitReason,
  GuardEvent,
  MatchFilters,
  MatchStreamEvent,
  MatchesResponse,
  OutcomesResponse,
  PassportResponse,
  Preferences,
  PreferencesResponse,
  PrepareFeedback,
  PreparePlan,
  TripPlan,
  RankedPosting,
  SkillPassport,
} from "./types.ts"
import { parseSse, type SseEvent } from "./features/chat/chat.ts"

export const base = import.meta.env.VITE_API_URL ?? "http://localhost:8000"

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

export function getHealth(deep = true): Promise<HealthResponse> {
  const query = deep ? "?deep=true" : ""
  return fetch(`${base}/health${query}`).then((response) => readJson<HealthResponse>(response))
}

/** Fired after a model request finishes, so demo mode can refresh the badge without polling. */
const modelListeners = new Set<() => void>()

export function onModelResponse(listener: () => void): () => void {
  modelListeners.add(listener)
  return () => modelListeners.delete(listener)
}

function noteModelResponse(): void {
  for (const listener of modelListeners) listener()
}

async function readModelJson<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response)
  noteModelResponse()
  return body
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
  }).then((response) => readModelJson<AskResponse>(response))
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
  }).then((response) => readModelJson<MatchesResponse>(response))
}

export async function streamMatches(
  passport: SkillPassport,
  filters: MatchFilters,
  topK: number,
  onEvent: (event: MatchStreamEvent) => void,
  signal?: AbortSignal,
): Promise<boolean> {
  const response = await fetch(`${base}/matches/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ passport, filters, top_k: topK }),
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
    for (const item of parsed.events) {
      const payload = asMatchEvent(item.data)
      if (payload) onEvent(payload)
    }
  }
  return true
}

export function postMatchExplain(
  passport: SkillPassport,
  postingId: string,
): Promise<{
  type: "explanation" | "explanation_error"
  posting_id: string
  reasons?: FitReason[]
  gaps?: string[]
  course_hints?: CourseHint[]
  guard_events?: GuardEvent[]
}> {
  return fetch(`${base}/matches/explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ passport, posting_id: postingId }),
  }).then((response) => readJson(response))
}

function asMatchEvent(data: unknown): MatchStreamEvent | null {
  if (!data || typeof data !== "object" || !("type" in data)) return null
  const type = (data as { type: string }).type
  if (type === "matches" || type === "explanation" || type === "explanation_error" || type === "done") {
    return data as MatchStreamEvent
  }
  return null
}

/** Extra evidence sent along with the CV. */
export interface ExtraSources {
  github?: string
}

export function postPassport(
  file: File,
  guards: Guards | null,
  extra: ExtraSources = {},
): Promise<PassportResponse> {
  const form = new FormData()
  form.append("file", file)
  if (extra.github?.trim()) form.append("github", extra.github.trim())
  if (guards) form.append("guards", JSON.stringify(guards))
  return fetch(`${base}/passport`, { method: "POST", body: form }).then((response) =>
    readModelJson<PassportResponse>(response),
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
  try {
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
  } finally {
    noteModelResponse()
  }
}

export function postAgentTurn(message: string, threadId: string | null, signal?: AbortSignal): Promise<AgentTurn> {
  return fetch(`${base}/agent/turn`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, thread_id: threadId }),
    signal,
  }).then((response) => readModelJson<AgentTurn>(response))
}

export function postAgentResume(threadId: string, approve: boolean): Promise<AgentTurn> {
  return fetch(`${base}/agent/resume`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, approve }),
  }).then((response) => readModelJson<AgentTurn>(response))
}

export function postPreparePlan(
  passport: SkillPassport,
  match: RankedPosting,
  previous: string[] = [],
): Promise<PreparePlan> {
  return fetch(`${base}/prepare/plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ passport, match, previous }),
  }).then((response) => readModelJson<PreparePlan>(response))
}

export function postPrepareFeedback(
  passport: SkillPassport,
  match: RankedPosting,
  question: string,
  answer: string,
): Promise<PrepareFeedback> {
  return fetch(`${base}/prepare/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ passport, match, question, answer }),
  }).then((response) => readModelJson<PrepareFeedback>(response))
}

export function postTrip(body: { from_station: string; to_station: string; date: string; interview_time: string }): Promise<TripPlan> {
  return fetch(`${base}/prepare/trip`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then((response) => readJson<TripPlan>(response))
}

export function postApplyDraft(passport: SkillPassport, match: RankedPosting): Promise<ApplicationDraft> {
  return fetch(`${base}/apply/draft`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ passport, match }),
  }).then((response) => readModelJson<ApplicationDraft>(response))
}

export async function streamApplyDraft(
  passport: SkillPassport,
  match: RankedPosting,
  onEvent: (event: DraftStreamEvent) => void,
  signal?: AbortSignal,
): Promise<boolean> {
  const response = await fetch(`${base}/drafts/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ passport, match }),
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
    for (const item of parsed.events) {
      const payload = item.data
      if (payload && typeof payload === "object" && "type" in payload) {
        onEvent(payload as DraftStreamEvent)
      }
    }
  }
  return true
}

export function getPreferences(): Promise<PreferencesResponse> {
  return fetch(`${base}/preferences`).then((response) => readJson<PreferencesResponse>(response))
}

export function putPreferences(preferences: Preferences): Promise<PreferencesResponse> {
  return fetch(`${base}/preferences`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(preferences),
  }).then((response) => readJson<PreferencesResponse>(response))
}

export function getApplications(): Promise<ApplicationsResponse> {
  return fetch(`${base}/applications`).then((response) => readJson<ApplicationsResponse>(response))
}

/** Call this only after the student confirmed the change on screen. */
export function putApplication(application: Omit<Application, "updated">): Promise<ApplicationsResponse> {
  return fetch(`${base}/applications`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...application, approved: true }),
  }).then((response) => readJson<ApplicationsResponse>(response))
}

export function getMatchOptions(): Promise<{ cities: string[] }> {
  return fetch(`${base}/matches/options`).then((response) => readJson<{ cities: string[] }>(response))
}
