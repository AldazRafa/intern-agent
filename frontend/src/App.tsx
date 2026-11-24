import { Navigate, Route, Routes } from "react-router"
import { AppShell } from "./app/AppShell.tsx"
import { Chat } from "./features/chat/Chat.tsx"
import { GuardrailPage } from "./pages/GuardrailPage.tsx"
import { MatchesPage } from "./pages/MatchesPage.tsx"
import { PassportPage } from "./pages/PassportPage.tsx"
import { PlaceholderPage } from "./pages/PlaceholderPage.tsx"
import { useUi } from "./store/ui.ts"

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Navigate to="/profile" replace />} />
        <Route path="/profile" element={<PassportPage />} />
        <Route
          path="/courses"
          element={
            <PlaceholderPage
              title="Courses"
              text="The CTAI course catalog from the LEHO MCP server comes here."
            />
          }
        />
        <Route path="/matches" element={<MatchesPage />} />
        <Route
          path="/prepare"
          element={
            <PlaceholderPage
              title="Prepare"
              text="Gaps, the courses that cover them, and interview prep for one match come here."
            />
          }
        />
        <Route
          path="/chat"
          element={
            <div className="-my-8 h-[calc(100svh-3.5rem)]">
              <Chat />
            </div>
          }
        />
        <Route path="/admin" element={<AdminRoute />} />
        <Route path="*" element={<Navigate to="/profile" replace />} />
      </Route>
    </Routes>
  )
}

/** The guardrail demo is reachable only when the API reports DEMO_MODE. */
function AdminRoute() {
  const health = useUi((state) => state.health)
  if (health.status === "loading") return null
  if (!health.demoMode) return <Navigate to="/profile" replace />
  return <GuardrailPage />
}
