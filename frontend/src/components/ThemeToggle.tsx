import { Monitor, Moon, Sun, type LucideIcon } from "lucide-react"
import { Button } from "@/components/ui/button.tsx"
import { useUi, type Theme } from "../store/ui.ts"

const ORDER: Theme[] = ["system", "light", "dark"]
const ICON: Record<Theme, LucideIcon> = { system: Monitor, light: Sun, dark: Moon }

/** Cycles system, light, dark. It shows the chosen setting, so an OS change never makes it stale. */
export function ThemeToggle() {
  const theme = useUi((state) => state.theme)
  const setTheme = useUi((state) => state.setTheme)
  const next = ORDER[(ORDER.indexOf(theme) + 1) % ORDER.length]
  const Icon = ICON[theme]
  const label = `Theme: ${theme}. Switch to ${next}.`
  return (
    <Button
      type="button"
      variant="outline"
      size="icon"
      aria-label={label}
      title={label}
      onClick={() => setTheme(next)}
    >
      <Icon />
    </Button>
  )
}
