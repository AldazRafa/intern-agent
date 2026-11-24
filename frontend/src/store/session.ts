import { create } from "zustand"
import { persist } from "zustand/middleware"
import type { GuardEvent, RankedPosting, SkillPassport } from "../types.ts"

interface SessionState {
  passport: SkillPassport | null
  passportEvents: GuardEvent[]
  matches: RankedPosting[]
  matchEvents: GuardEvent[]
  setPassport: (passport: SkillPassport, events: GuardEvent[]) => void
  clearPassport: () => void
  setMatches: (matches: RankedPosting[], events: GuardEvent[]) => void
}

const NO_MATCHES = { matches: [], matchEvents: [] }

/**
 * One student session, kept in localStorage so a page change or a reload does
 * not lose the passport. Matches belong to one passport, so a new or cleared
 * passport drops them.
 */
export const useSession = create<SessionState>()(
  persist(
    (set) => ({
      passport: null,
      passportEvents: [],
      ...NO_MATCHES,
      setPassport: (passport, events) => set({ passport, passportEvents: events, ...NO_MATCHES }),
      clearPassport: () => set({ passport: null, passportEvents: [], ...NO_MATCHES }),
      setMatches: (matches, events) => set({ matches, matchEvents: events }),
    }),
    { name: "internagent-session", version: 1 },
  ),
)
