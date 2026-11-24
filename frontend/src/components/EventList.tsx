import { Badge } from "@/components/ui/badge.tsx"
import type { GuardEvent, GuardVerdict } from "../types.ts"

const verdictClass: Record<GuardVerdict, string> = {
  allow: "border-allow/40 bg-allow-bg text-allow",
  block: "border-block/40 bg-block-bg text-block",
  flag: "border-flag/40 bg-flag-bg text-flag",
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
