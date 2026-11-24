import { useState } from "react"
import { Button } from "@/components/ui/button.tsx"
import { GuardrailPage } from "./pages/GuardrailPage.tsx"
import { MatchesPage } from "./pages/MatchesPage.tsx"
import { PassportPage } from "./pages/PassportPage.tsx"
import type { SkillPassport } from "./types.ts"

type Screen = "passport" | "matches" | "guardrails"

export default function App() {
  const [screen, setScreen] = useState<Screen>("passport")
  const [passport, setPassport] = useState<SkillPassport | null>(null)
  return (
    <div className="mx-auto min-h-screen max-w-5xl space-y-8 px-4 py-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">InternAgent</h1>
          <p className="text-sm text-muted-foreground">Local internship copilot</p>
        </div>
        <div className="flex gap-2">
          <Button
            type="button"
            variant={screen === "passport" ? "default" : "outline"}
            onClick={() => setScreen("passport")}
          >
            Passport
          </Button>
          <Button
            type="button"
            variant={screen === "matches" ? "default" : "outline"}
            onClick={() => setScreen("matches")}
          >
            Matches
          </Button>
          <Button
            type="button"
            variant={screen === "guardrails" ? "default" : "outline"}
            onClick={() => setScreen("guardrails")}
          >
            Guardrails
          </Button>
        </div>
      </header>
      {screen === "passport" ? <PassportPage onPassport={setPassport} /> : null}
      {screen === "matches" ? <MatchesPage passport={passport} /> : null}
      {screen === "guardrails" ? <GuardrailPage /> : null}
    </div>
  )
}
