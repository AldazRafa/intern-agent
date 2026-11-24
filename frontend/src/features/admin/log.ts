import type { GuardEvent } from "../../types.ts"

export type RequestKind = "passport" | "ask" | "matches" | "courses"

export interface LoggedGuardEvent extends GuardEvent {
  id: string
  at: number
  request: RequestKind
}

export const MAX_LOG = 200

/** Newest first, capped. Events of one response keep their order. */
export function appendEvents(
  log: LoggedGuardEvent[],
  request: RequestKind,
  events: GuardEvent[],
  at: number,
): LoggedGuardEvent[] {
  const added = events.map((event, index) => ({ ...event, id: `${at}-${request}-${index}`, at, request }))
  return [...added, ...log].slice(0, MAX_LOG)
}

export function clock(at: number): string {
  return new Date(at).toLocaleTimeString("en-GB")
}
