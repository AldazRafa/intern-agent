import { create } from "zustand"
import { persist } from "zustand/middleware"

export type Theme = "light" | "dark" | "system"

export interface Health {
  status: "loading" | "ok" | "offline"
  model: string | null
  demoMode: boolean
}

interface UiState {
  theme: Theme
  health: Health
  setTheme: (theme: Theme) => void
  setHealth: (health: Health) => void
}

const prefersDark = window.matchMedia("(prefers-color-scheme: dark)")

export function isDark(theme: Theme): boolean {
  return theme === "dark" || (theme === "system" && prefersDark.matches)
}

function apply(theme: Theme): void {
  document.documentElement.classList.toggle("dark", isDark(theme))
}

/** Look-and-feel choices. Kept apart from the session so clearing one never resets the other. */
export const useUi = create<UiState>()(
  persist(
    (set) => ({
      theme: "system",
      // Demo mode stays off until the API says otherwise, so Admin never flashes open.
      health: { status: "loading", model: null, demoMode: false },
      setTheme: (theme) => set({ theme }),
      setHealth: (health) => set({ health }),
    }),
    {
      name: "internagent-ui",
      version: 1,
      partialize: (state) => ({ theme: state.theme }),
    },
  ),
)

apply(useUi.getState().theme)
useUi.subscribe((state) => apply(state.theme))
prefersDark.addEventListener("change", () => apply(useUi.getState().theme))
