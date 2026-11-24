import { cn } from "cn"

/** A 0..1 value as a bar. The number next to it carries the meaning, so the bar is decorative. */
export function ScoreBar({ value, className }: { value: number; className?: string }) {
  return (
    <div aria-hidden className={cn("h-2 w-full overflow-hidden rounded-full bg-muted", className)}>
      <div className="h-full rounded-full bg-brand" style={{ width: `${Math.round(value * 100)}%` }} />
    </div>
  )
}
