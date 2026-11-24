import { ApiError, postMatches } from "../../api.ts"
import { useGuardLog } from "../../store/guards.ts"
import { useSession } from "../../store/session.ts"

// Only the newest ranking may write the session.
let latestRanking = 0

/** Rank postings for the current passport with the chosen filters. */
export async function rankMatches(): Promise<void> {
  const { passport, filters, startRanking } = useSession.getState()
  if (!passport) return
  const ranking = ++latestRanking
  const settings = { ...filters }
  startRanking()
  // A ranking belongs to the passport it was asked for. A late answer for an old one is dropped.
  const stale = () => ranking !== latestRanking || useSession.getState().passport !== passport
  try {
    const response = await postMatches(passport, { type: settings.type, city: settings.city }, settings.topK)
    useGuardLog.getState().log("matches", response.guard_events)
    if (stale()) return
    useSession.getState().setMatches(response.matches, response.guard_events, settings)
  } catch (caught) {
    if (stale()) return
    useSession
      .getState()
      .failRanking(caught instanceof ApiError ? caught.message : "The match request failed.")
  }
}
