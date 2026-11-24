import { Ban, Check, Flag, type LucideIcon } from "lucide-react"
import { Badge } from "@/components/ui/badge.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table.tsx"
import { useGuardLog } from "../../store/guards.ts"
import type { GuardVerdict } from "../../types.ts"
import { clock } from "./log.ts"

// Colour, an icon and the word: a verdict is never shown by colour alone.
const VERDICT: Record<GuardVerdict, { icon: LucideIcon; className: string }> = {
  allow: { icon: Check, className: "border-allow/40 bg-allow-bg text-allow" },
  flag: { icon: Flag, className: "border-flag/40 bg-flag-bg text-flag" },
  block: { icon: Ban, className: "border-block/40 bg-block-bg text-block" },
}

export function VerdictBadge({ verdict }: { verdict: GuardVerdict }) {
  const { icon: Icon, className } = VERDICT[verdict]
  return (
    <Badge variant="outline" className={className}>
      <Icon aria-hidden /> {verdict}
    </Badge>
  )
}

/** Every guard verdict of this visit, newest first. */
export function EventLog() {
  const events = useGuardLog((state) => state.events)
  const clear = useGuardLog((state) => state.clear)
  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold">Event log</h3>
        <Button type="button" variant="outline" size="sm" onClick={clear} disabled={events.length === 0}>
          Clear
        </Button>
      </div>
      {events.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          No guard events yet. Run a preset, upload a CV, rank matches or ask a question.
        </p>
      ) : (
        <div className="rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Time</TableHead>
                <TableHead>Request</TableHead>
                <TableHead>Layer</TableHead>
                <TableHead>Verdict</TableHead>
                <TableHead>Detail</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {events.map((event) => (
                <TableRow key={event.id}>
                  <TableCell className="tabular-nums text-muted-foreground">{clock(event.at)}</TableCell>
                  <TableCell>{event.request}</TableCell>
                  <TableCell className="font-medium">{event.layer}</TableCell>
                  <TableCell>
                    <VerdictBadge verdict={event.verdict} />
                  </TableCell>
                  <TableCell className="font-mono text-xs whitespace-normal">{event.detail}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </section>
  )
}
