import { ApiError, postMatchExplain, postMatches, streamMatches } from "../../api.ts"
import { useGuardLog } from "../../store/guards.ts"
import { useSession } from "../../store/session.ts"
import type { MatchStreamEvent } from "../../types.ts"

// Only the newest ranking may write the session.
let latestRanking = 0

/** Rank postings for the current passport with the chosen filters. */
export async function rankMatches(): Promise<void> {
  const { passport, filters, startRanking } = useSession.getState()
  if (!passport) return
  const ranking = ++latestRanking
  const settings = { ...filters }
  startRanking()
  const stale = () => ranking !== latestRanking || useSession.getState().passport !== passport
  try {
    const streamed = await streamMatches(
      passport,
      { type: settings.type, city: settings.city },
      settings.topK,
      (event) => {
        if (stale()) return
        applyStreamEvent(event)
      },
    )
    if (stale()) return
    if (!streamed) {
      const response = await postMatches(passport, { type: settings.type, city: settings.city }, settings.topK)
      useGuardLog.getState().log("matches", response.guard_events)
      if (stale()) return
      useSession.getState().setMatches(response.matches, response.guard_events, settings)
      return
    }
    useSession.getState().finishRanking()
  } catch (caught) {
    if (stale()) return
    useSession
      .getState()
      .failRanking(caught instanceof ApiError ? caught.message : "The match request failed.")
  }
}

export function applyStreamEvent(event: MatchStreamEvent): void {
  const session = useSession.getState()
  if (event.type === "matches") {
    const settings = session.filters
    session.setRankedCards(event.items, { ...settings })
    return
  }
  if (event.type === "explanation") {
    useGuardLog.getState().log("matches", event.guard_events ?? [])
    session.patchExplanation(
      event.posting_id,
      { fits: event.reasons, gaps: event.gaps, course_hints: event.course_hints },
      event.guard_events ?? [],
    )
    return
  }
  if (event.type === "explanation_error") {
    session.failExplanation(event.posting_id)
  }
}

export async function retryExplanation(postingId: string): Promise<void> {
  const { passport, patchExplanation } = useSession.getState()
  if (!passport) return
  useSession.setState((state) => ({ explainStatus: { ...state.explainStatus, [postingId]: "pending" } }))
  try {
    const body = await postMatchExplain(passport, postingId)
    if (body.type === "explanation_error") {
      useSession.getState().failExplanation(postingId)
      return
    }
    useGuardLog.getState().log("matches", body.guard_events ?? [])
    patchExplanation(
      postingId,
      { fits: body.reasons ?? [], gaps: body.gaps ?? [], course_hints: body.course_hints ?? [] },
      body.guard_events ?? [],
    )
  } catch {
    useSession.getState().failExplanation(postingId)
  }
}

