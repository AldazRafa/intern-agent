import { useEffect } from "react"
import { MessageSquare, Plus, X } from "lucide-react"
import { Outlet, useLocation } from "react-router"
import { getHealth, onModelResponse } from "../api.ts"
import { ThemeToggle } from "../components/ThemeToggle.tsx"
import { Badge } from "@/components/ui/badge.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Chat } from "../features/chat/Chat.tsx"
import { useChat } from "../store/chat.ts"
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar.tsx"
import { TooltipProvider } from "@/components/ui/tooltip.tsx"
import { modelProblem, useUi } from "../store/ui.ts"
import { AppSidebar } from "./AppSidebar.tsx"
import { Stepper } from "./Stepper.tsx"

export function AppShell() {
  const health = useUi((state) => state.health)
  const setHealth = useUi((state) => state.setHealth)
  const chatOpen = useUi((state) => state.chatOpen)
  const setChatOpen = useUi((state) => state.setChatOpen)
  const newThread = useChat((state) => state.newThread)
  // The chat page shows the same conversation full width, so the panel stays closed there.
  const { pathname } = useLocation()
  const panel = chatOpen && pathname !== "/chat"

  useEffect(() => {
    getHealth()
      .then((body) =>
        setHealth({
          status: "ok",
          model: body.model,
          demoMode: body.demo_mode,
          activeProvider: body.active_provider ?? null,
          ollama: body.ollama ?? null,
          modelReady: body.model_ready ?? null,
          mcpDown: Object.entries(body.mcp ?? {})
            .filter(([, up]) => !up)
            .map(([name]) => name),
        }),
      )
      .catch(() =>
        setHealth({ status: "offline", model: null, demoMode: false, activeProvider: null, ollama: null, modelReady: null, mcpDown: [] }),
      )
  }, [setHealth])

  useEffect(() => {
    return onModelResponse(() => {
      if (!useUi.getState().health.demoMode) return
      getHealth(false)
        .then((body) => {
          const current = useUi.getState().health
          setHealth({
            status: "ok",
            model: body.model,
            demoMode: body.demo_mode,
            activeProvider: body.active_provider ?? null,
            ollama: current.ollama,
            modelReady: current.modelReady,
            mcpDown: current.mcpDown,
          })
        })
        .catch(() => undefined)
    })
  }, [setHealth])

  return (
    <TooltipProvider>
      <SidebarProvider>
        <AppSidebar />
        <SidebarInset>
          <header className="sticky top-0 z-10 border-b bg-background relative">
            <div className="flex h-14">
              <div className="relative flex min-w-0 flex-1 items-center">
                <SidebarTrigger className="absolute left-4" />
                <div className="mx-auto flex w-full max-w-3xl justify-center px-6">
                  <Stepper />
                </div>
              </div>
              {panel ? <div className="w-[400px] shrink-0 max-xl:hidden" aria-hidden /> : null}
            </div>
            <div className="absolute right-4 top-0 flex h-14 items-center gap-2">
              <HealthPill />
              <Button
                type="button"
                variant={panel ? "default" : "outline"}
                size="icon"
                aria-label={panel ? "Close chat" : "Open chat"}
                aria-pressed={panel}
                title="Chat"
                onClick={() => setChatOpen(!chatOpen)}
              >
                <MessageSquare />
              </Button>
              <ThemeToggle />
            </div>
          </header>
          {health.status === "offline" ? (
            <p role="alert" className="border-b border-block/40 bg-block-bg px-4 py-2 text-sm text-block">
              The local API is not reachable. Start it from the repo root with{" "}
              <code>uvicorn app.main:app --app-dir backend</code>, then reload.
            </p>
          ) : null}
          {modelProblem(health) ? (
            <p role="alert" className="border-b border-flag/40 bg-flag-bg px-4 py-2 text-sm text-flag">
              {modelProblem(health) === "ollama" ? (
                <>
                  Ollama is not running, so uploads, ranking and chat will fail. Start it with{" "}
                  <code>ollama serve</code>, then reload.
                </>
              ) : (
                <>
                  The model {health.model} is not pulled. Run <code>ollama pull {health.model}</code>, then reload.
                </>
              )}
            </p>
          ) : null}
          {health.mcpDown.length > 0 ? (
            <p role="status" className="border-b border-flag/40 bg-flag-bg px-4 py-2 text-sm text-flag">
              Not running: {health.mcpDown.map((name) => `${name} MCP server`).join(" and ")}. Start it with{" "}
              <code>python mcp_servers/{health.mcpDown[0]}/server.py</code>. Courses and the agent need it.
            </p>
          ) : null}
          <div className="flex min-h-0 flex-1">
            <div className="min-w-0 flex-1">
              <main className="mx-auto w-full max-w-3xl px-6 py-8">
                <Outlet />
              </main>
            </div>
            {panel ? (
              <aside
                aria-label="Chat"
                className="sticky top-14 flex h-[calc(100svh-3.5rem)] w-[400px] shrink-0 flex-col border-l bg-background max-xl:fixed max-xl:right-0 max-xl:z-20 max-xl:max-w-full max-xl:shadow-lg"
              >
                <div className="flex items-center justify-between border-b px-4 py-2">
                  <p className="font-medium">Chat</p>
                  <div className="flex gap-1">
                    <Button type="button" variant="ghost" size="sm" onClick={newThread}>
                      <Plus /> New
                    </Button>
                    <Button type="button" variant="ghost" size="icon" aria-label="Close chat" onClick={() => setChatOpen(false)}>
                      <X />
                    </Button>
                  </div>
                </div>
                <Chat />
              </aside>
            ) : null}
          </div>
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  )
}

/** Short name for the pill. Claude stays "Claude Sonnet"; a local model keeps its own name, such as qwen3:8b. */
function modelLabel(model: string | null): string {
  if (!model) return "model"
  if (model.startsWith("claude-")) return "Claude Sonnet"
  return model
}

function HealthPill() {
  const health = useUi((state) => state.health)
  if (health.status === "loading") return <Badge variant="outline">Checking…</Badge>
  if (health.status === "offline") return <Badge variant="outline" className="border-block/40 text-block">API offline</Badge>
  if (modelProblem(health)) {
    return (
      <Badge variant="outline" className="border-flag/40 text-flag">
        {modelProblem(health) === "ollama" ? "Ollama offline" : "Model missing"}
      </Badge>
    )
  }
  const name = modelLabel(health.model)
  const label = health.demoMode ? `Demo · ${name}` : name
  return (
    <Badge variant="outline" className="font-normal text-muted-foreground">
      {label}
    </Badge>
  )
}
