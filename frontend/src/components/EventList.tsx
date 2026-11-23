import { Badge } from "@/components/ui/badge.tsx"
import type { GuardEvent, GuardVerdict } from "../types.ts"

const verdictClass: Record<GuardVerdict, string> = {
  allow: "border-emerald-300 bg-emerald-100 text-emerald-950",
  block: "border-red-300 bg-red-100 text-red-950",
  flag: "border-amber-300 bg-amber-100 text-amber-950",
}

export function EventList({ events }: { events: GuardEvent[] }) {
  if (events.length === 0) {
    return <p className="text-sm text-muted-foreground">No guard events.</p>
  }
  return (
    <ul className="space-y-2">
      {events.map((event, index) => (
        <li key={`${event.layer}-${index}`} className="flex flex-wrap items-start gap-2 text-sm">
          <Badge variant="outline" className={verdictClass[event.verdict]}>
            {event.verdict}
          </Badge>
          <span className="font-medium">{event.layer}</span>
          <span className="text-muted-foreground">{event.detail}</span>
        </li>
      ))}
    </ul>
  )
}
