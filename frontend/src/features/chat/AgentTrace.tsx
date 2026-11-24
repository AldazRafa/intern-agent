import { Ban, Check, Cpu, Flag, Wrench, type LucideIcon } from "lucide-react"
import { cn } from "cn"
import type { TraceEvent } from "../../types.ts"

const KIND: Record<TraceEvent["kind"], LucideIcon> = { model: Cpu, tool: Wrench, guard: Check }

function verdictIcon(detail: string): { icon: LucideIcon; className: string } {
  if (detail.startsWith("block")) return { icon: Ban, className: "text-block" }
  if (detail.startsWith("flag")) return { icon: Flag, className: "text-flag" }
  return { icon: Check, className: "text-allow" }
}

/** Every step the agent took for one answer, with the guard verdicts in between. */
export function AgentTrace({ events }: { events: TraceEvent[] }) {
  return (
    <details className="rounded-lg border bg-card text-sm">
      <summary className="cursor-pointer px-3 py-2 font-medium">Steps ({events.length})</summary>
      <ol className="space-y-1 border-t px-3 py-2">
        {events.map((event, index) => {
          const { icon: Icon, className } =
            event.kind === "guard" ? verdictIcon(event.detail) : { icon: KIND[event.kind], className: "text-muted-foreground" }
          return (
            <li key={`${index}-${event.name}`} className="flex items-start gap-2">
              <Icon className={cn("mt-0.5 size-3.5 shrink-0", className)} aria-hidden />
              <span>
                <span className="font-medium">
                  {event.kind} · {event.name}
                </span>{" "}
                <span className="text-muted-foreground">{event.detail}</span>
              </span>
            </li>
          )
        })}
      </ol>
    </details>
  )
}
