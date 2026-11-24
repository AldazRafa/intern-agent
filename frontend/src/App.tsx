import type { ReactElement } from "react"
import { Navigate, Route, Routes } from "react-router"
import { AppShell } from "./app/AppShell.tsx"
import { Chat } from "./features/chat/Chat.tsx"
import { ApplicationsPage } from "./pages/ApplicationsPage.tsx"
import { CoursesPage } from "./pages/CoursesPage.tsx"
import { MetricsPage } from "./pages/MetricsPage.tsx"
import { GuardrailPage } from "./pages/GuardrailPage.tsx"
import { MatchesPage } from "./pages/MatchesPage.tsx"
import { PassportPage } from "./pages/PassportPage.tsx"
import { OnboardingPage } from "./pages/OnboardingPage.tsx"
import { PreparePage } from "./pages/PreparePage.tsx"
import { useUi } from "./store/ui.ts"

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Navigate to="/profile" replace />} />
        <Route path="/profile" element={<PassportPage />} />
        <Route path="/courses" element={<CoursesPage />} />
        <Route path="/matches" element={<MatchesPage />} />
        <Route path="/prepare" element={<PreparePage />} />
        <Route
          path="/chat"
          element={
            <div className="-my-8 h-[calc(100svh-3.5rem)]">
              <Chat />
            </div>
          }
        />
        <Route path="/onboarding" element={<OnboardingPage />} />
        <Route path="/applications" element={<ApplicationsPage />} />
        <Route path="/metrics" element={<DemoRoute page={<MetricsPage />} />} />
        <Route path="/admin" element={<DemoRoute page={<GuardrailPage />} />} />
        <Route path="*" element={<Navigate to="/profile" replace />} />
      </Route>
    </Routes>
  )
}

/** Metrics and the guardrail demo are reachable only when the API reports DEMO_MODE. */
function DemoRoute({ page }: { page: ReactElement }) {
  const health = useUi((state) => state.health)
  if (health.status === "loading") return null
  if (!health.demoMode) return <Navigate to="/profile" replace />
  return page
}
