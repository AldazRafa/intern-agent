import { create } from "zustand"
import { persist } from "zustand/middleware"

export type Theme = "light" | "dark" | "system"

interface UiState {
  theme: Theme
  setTheme: (theme: Theme) => void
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
      setTheme: (theme) => set({ theme }),
    }),
    { name: "internagent-ui", version: 1 },
  ),
)

apply(useUi.getState().theme)
useUi.subscribe((state) => apply(state.theme))
prefersDark.addEventListener("change", () => apply(useUi.getState().theme))
