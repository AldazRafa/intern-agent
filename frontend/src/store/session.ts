import { create } from "zustand"
import { persist } from "zustand/middleware"
import type { GuardEvent, RankedPosting, SkillPassport } from "../types.ts"

interface SessionState {
  passport: SkillPassport | null
  passportEvents: GuardEvent[]
  passportStatus: "idle" | "loading" | "error"
  passportError: string | null
  matches: RankedPosting[]
  matchEvents: GuardEvent[]
  startUpload: () => void
  failUpload: (message: string) => void
  setPassport: (passport: SkillPassport, events: GuardEvent[]) => void
  clearPassport: () => void
  setMatches: (matches: RankedPosting[], events: GuardEvent[]) => void
}

const NO_PASSPORT = { passport: null, passportEvents: [] }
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
      passportStatus: "idle",
      passportError: null,
      ...NO_MATCHES,
      startUpload: () => set({ passportStatus: "loading", passportError: null }),
      failUpload: (message) =>
        set({ ...NO_PASSPORT, ...NO_MATCHES, passportStatus: "error", passportError: message }),
      setPassport: (passport, events) =>
        set({ passport, passportEvents: events, ...NO_MATCHES, passportStatus: "idle", passportError: null }),
      clearPassport: () =>
        set({ ...NO_PASSPORT, ...NO_MATCHES, passportStatus: "idle", passportError: null }),
      setMatches: (matches, events) => set({ matches, matchEvents: events }),
    }),
    {
      name: "internagent-session",
      version: 1,
      // The upload status is never saved, so a reload cannot show a stuck spinner.
      partialize: ({ passport, passportEvents, matches, matchEvents }) => ({
        passport,
        passportEvents,
        matches,
        matchEvents,
      }),
    },
  ),
)
