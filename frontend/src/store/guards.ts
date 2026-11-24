import { create } from "zustand"
import { appendEvents, type LoggedGuardEvent, type RequestKind } from "../features/admin/log.ts"
import type { GuardEvent } from "../types.ts"

interface GuardLogState {
  events: LoggedGuardEvent[]
  log: (request: RequestKind, events: GuardEvent[]) => void
  clear: () => void
}

/** Every guard verdict since the page was loaded, from any screen. Not saved. */
export const useGuardLog = create<GuardLogState>()((set) => ({
  events: [],
  log: (request, events) => set((state) => ({ events: appendEvents(state.events, request, events, Date.now()) })),
  clear: () => set({ events: [] }),
}))
