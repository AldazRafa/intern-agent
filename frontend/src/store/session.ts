import { create } from "zustand"
import { persist } from "zustand/middleware"
import type { GuardEvent, MatchFilters, RankedPosting, SkillPassport } from "../types.ts"

export type CourseYear = "1ba" | "2ba" | "3ba" | "all"

export interface RankSettings extends MatchFilters {
  topK: number
}

interface SessionState {
  passport: SkillPassport | null
  passportEvents: GuardEvent[]
  passportStatus: "idle" | "loading" | "error"
  passportError: string | null
  matches: RankedPosting[]
  matchEvents: GuardEvent[]
  /** What the student picked for the next ranking. */
  filters: RankSettings
  /** What the matches on screen were ranked with. Null until a ranking ran. */
  rankedWith: RankSettings | null
  matchesStatus: "idle" | "loading" | "error"
  matchesError: string | null
  selectedMatchId: string | null
  /** Ticked items on the Prepare screen, per match id. */
  prepareDone: Record<string, string[]>
  /** The CTAI year picked on Courses. Null until the student picks one. */
  courseYear: CourseYear | null
  startUpload: () => void
  failUpload: (message: string) => void
  setPassport: (passport: SkillPassport, events: GuardEvent[]) => void
  clearPassport: () => void
  setFilters: (filters: Partial<RankSettings>) => void
  startRanking: () => void
  failRanking: (message: string) => void
  setMatches: (matches: RankedPosting[], events: GuardEvent[], rankedWith: RankSettings) => void
  selectMatch: (id: string | null) => void
  togglePrepare: (matchId: string, item: string) => void
  setCourseYear: (year: CourseYear) => void
}

const NO_PASSPORT = { passport: null, passportEvents: [], prepareDone: {} }
const NO_MATCHES = {
  matches: [],
  matchEvents: [],
  rankedWith: null,
  matchesStatus: "idle" as const,
  matchesError: null,
  selectedMatchId: null,
}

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
      prepareDone: {},
      passportStatus: "idle",
      passportError: null,
      ...NO_MATCHES,
      filters: { type: null, city: null, topK: 5 },
      courseYear: null,
      setCourseYear: (courseYear) => set({ courseYear }),
      startUpload: () => set({ passportStatus: "loading", passportError: null }),
      failUpload: (message) =>
        set({ ...NO_PASSPORT, ...NO_MATCHES, passportStatus: "error", passportError: message }),
      setPassport: (passport, events) =>
        set({ passport, passportEvents: events, prepareDone: {}, ...NO_MATCHES, passportStatus: "idle", passportError: null }),
      clearPassport: () =>
        set({ ...NO_PASSPORT, ...NO_MATCHES, passportStatus: "idle", passportError: null }),
      setFilters: (filters) => set((state) => ({ filters: { ...state.filters, ...filters } })),
      startRanking: () => set({ matchesStatus: "loading", matchesError: null }),
      failRanking: (message) => set({ ...NO_MATCHES, matchesStatus: "error", matchesError: message }),
      setMatches: (matches, events, rankedWith) =>
        set({ ...NO_MATCHES, matches, matchEvents: events, rankedWith }),
      selectMatch: (id) => set({ selectedMatchId: id }),
      togglePrepare: (matchId, item) =>
        set((state) => {
          const done = state.prepareDone[matchId] ?? []
          const next = done.includes(item) ? done.filter((id) => id !== item) : [...done, item]
          return { prepareDone: { ...state.prepareDone, [matchId]: next } }
        }),
    }),
    {
      name: "internagent-session",
      version: 2,
      // Preserve the passport, but starter rankings and their preparation state are stale.
      migrate: (persisted) => ({
        ...NO_PASSPORT,
        filters: { type: null, city: null, topK: 5 },
        courseYear: null,
        ...(persisted as Partial<SessionState>),
        ...NO_MATCHES,
        prepareDone: {},
      }),
      // The upload and ranking status are never saved, so a reload cannot show a stuck spinner.
      partialize: ({ passport, passportEvents, matches, matchEvents, filters, rankedWith, selectedMatchId, prepareDone, courseYear }) => ({
        passport,
        passportEvents,
        matches,
        matchEvents,
        filters,
        rankedWith,
        selectedMatchId,
        prepareDone,
        courseYear,
      }),
    },
  ),
)
