import { Moon, Sun } from "lucide-react"
import { Button } from "@/components/ui/button.tsx"
import { isDark, useUi } from "../store/ui.ts"

export function ThemeToggle() {
  const theme = useUi((state) => state.theme)
  const setTheme = useUi((state) => state.setTheme)
  const dark = isDark(theme)
  const label = dark ? "Switch to light theme" : "Switch to dark theme"
  return (
    <Button
      type="button"
      variant="outline"
      size="icon"
      aria-label={label}
      title={label}
      onClick={() => setTheme(dark ? "light" : "dark")}
    >
      {dark ? <Sun /> : <Moon />}
    </Button>
  )
}
