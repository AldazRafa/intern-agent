import { Ban, Check, Flag, Minus, type LucideIcon } from "lucide-react"
import { pipelineSteps, type Tone } from "../pipeline.ts"
import type { PipelineInput } from "../pipeline.ts"

const TONE: Record<Tone, { icon: LucideIcon; word: string; className: string }> = {
  green: { icon: Check, word: "passed", className: "border-allow/40 bg-allow-bg text-allow" },
  amber: { icon: Flag, word: "flagged", className: "border-flag/40 bg-flag-bg text-flag" },
  red: { icon: Ban, word: "blocked", className: "border-block/40 bg-block-bg text-block" },
  grey: { icon: Minus, word: "skipped", className: "border-border bg-skip-bg text-skip" },
}

const STAGGER_MS = 120

/** One request as a row of steps. The steps appear left to right so a room can follow it. */
export function Pipeline(input: PipelineInput) {
  const steps = pipelineSteps(input)
  return (
    <div className="space-y-3">
      <ol className="flex flex-wrap items-stretch gap-y-3">
        {steps.map((step, index) => {
          const { icon: Icon, word, className } = TONE[step.tone]
          return (
            <li key={step.id} className="flex items-center">
              {index > 0 ? <span aria-hidden className="h-px w-2 bg-border" /> : null}
              <div
                className={`flex animate-in flex-col gap-1 rounded-lg border px-2 py-1.5 text-xs fade-in fill-mode-both motion-reduce:animate-none ${className}`}
                style={{ animationDelay: `${index * STAGGER_MS}ms` }}
              >
                <span className="font-medium whitespace-nowrap">{step.label}</span>
                <span className="flex items-center gap-1 text-xs">
                  <Icon className="size-3" aria-hidden /> {word}
                </span>
              </div>
            </li>
          )
        })}
      </ol>
      <p className="text-sm text-muted-foreground">
        Passed means that step ran and found nothing. Skipped means it was off or was never reached. Only the
        input guard, the topic guard, the ingestion scan and the leak check send their own events.
      </p>
    </div>
  )
}
