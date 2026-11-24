import type {
  AskResponse,
  Guards,
  HealthResponse,
  MatchFilters,
  MatchesResponse,
  PassportResponse,
  SkillPassport,
} from "./types.ts"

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
  return fetch(`${base}/health`).then((response) => readJson<HealthResponse>(response))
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
