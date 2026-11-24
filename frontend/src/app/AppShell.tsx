import { useEffect } from "react"
import { Outlet } from "react-router"
import { getHealth } from "../api.ts"
import { ThemeToggle } from "../components/ThemeToggle.tsx"
import { Badge } from "@/components/ui/badge.tsx"
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar.tsx"
import { TooltipProvider } from "@/components/ui/tooltip.tsx"
import { useUi } from "../store/ui.ts"
import { AppSidebar } from "./AppSidebar.tsx"
import { Stepper } from "./Stepper.tsx"

export function AppShell() {
  const health = useUi((state) => state.health)
  const setHealth = useUi((state) => state.setHealth)

  useEffect(() => {
    getHealth()
      .then((body) => setHealth({ status: "ok", model: body.model, demoMode: body.demo_mode }))
      .catch(() => setHealth({ status: "offline", model: null, demoMode: false }))
  }, [setHealth])

  return (
    <TooltipProvider>
      <SidebarProvider>
        <AppSidebar />
        <SidebarInset>
          <header className="sticky top-0 z-10 flex h-14 items-center gap-3 border-b bg-background px-4">
            <SidebarTrigger />
            <Stepper />
            <div className="ml-auto flex items-center gap-2">
              {health.demoMode ? <Badge variant="outline">Demo</Badge> : null}
              <HealthPill />
              <ThemeToggle />
            </div>
          </header>
          {health.status === "offline" ? (
            <p role="alert" className="border-b border-block/40 bg-block-bg px-4 py-2 text-sm text-block">
              The local API is not reachable. Start it from the repo root with{" "}
              <code>uvicorn app.main:app --app-dir backend</code>, then reload.
            </p>
          ) : null}
          <main className="mx-auto w-full max-w-3xl px-6 py-8">
            <Outlet />
          </main>
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  )
}

function HealthPill() {
  const health = useUi((state) => state.health)
  if (health.status === "loading") return <Badge variant="outline">Checking…</Badge>
  if (health.status === "offline") return <Badge variant="outline" className="border-block/40 text-block">API offline</Badge>
  return <Badge variant="outline">{health.model} · local</Badge>
}
