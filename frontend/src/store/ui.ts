import { create } from "zustand"
import { persist } from "zustand/middleware"

export type Theme = "light" | "dark" | "system"

export interface Health {
  status: "loading" | "ok" | "offline"
  model: string | null
  demoMode: boolean
  /** Who answered the last chat call, when the API says so. */
  activeProvider: "claude" | "ollama" | null
  /** Null when the API did not say (offline, or an older API). */
  ollama: boolean | null
  modelReady: boolean | null
  /** MCP servers that did not answer the deep health check. */
  mcpDown: string[]
}

/** What stops the local model from answering, if anything. */
export function modelProblem(health: Health): "ollama" | "model" | null {
  if (health.ollama === false) return "ollama"
  if (health.modelReady === false) return "model"
  return null
}

interface UiState {
  theme: Theme
  chatOpen: boolean
  /** Chat through the agent with tools instead of the grounded chat. */
  agentMode: boolean
  health: Health
  setTheme: (theme: Theme) => void
  setHealth: (health: Health) => void
  setChatOpen: (open: boolean) => void
  setAgentMode: (on: boolean) => void
}

const prefersDark = window.matchMedia("(prefers-color-scheme: dark)")

function isDark(theme: Theme): boolean {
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
      chatOpen: false,
      agentMode: false,
      // Demo mode stays off until the API says otherwise, so Admin never flashes open.
      health: { status: "loading", model: null, demoMode: false, activeProvider: null, ollama: null, modelReady: null, mcpDown: [] },
      setTheme: (theme) => set({ theme }),
      setHealth: (health) => set({ health }),
      setChatOpen: (chatOpen) => set({ chatOpen }),
      setAgentMode: (agentMode) => set({ agentMode }),
    }),
    {
      name: "internagent-ui",
      version: 1,
      partialize: (state) => ({ theme: state.theme, chatOpen: state.chatOpen, agentMode: state.agentMode }),
    },
  ),
)

apply(useUi.getState().theme)
useUi.subscribe((state) => apply(state.theme))
prefersDark.addEventListener("change", () => apply(useUi.getState().theme))
