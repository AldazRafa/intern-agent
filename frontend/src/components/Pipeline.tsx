import { pipelineSteps, type Tone } from "../pipeline.ts"
import type { PipelineInput } from "../pipeline.ts"

const toneClass: Record<Tone, string> = {
  green: "border-allow/40 bg-allow-bg text-allow",
  red: "border-block/40 bg-block-bg text-block",
  amber: "border-flag/40 bg-flag-bg text-flag",
  grey: "border-border bg-skip-bg text-skip",
}

export function Pipeline(input: PipelineInput) {
  const steps = pipelineSteps(input)
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        {steps.map((step, index) => (
          <div key={step.id} className="flex items-center gap-2">
            <div className={`rounded-lg border px-3 py-2 text-sm font-medium ${toneClass[step.tone]}`}>
              {step.label}
            </div>
            {index < steps.length - 1 ? <span className="text-muted-foreground">→</span> : null}
          </div>
        ))}
      </div>
      <p className="text-sm text-muted-foreground">
        Green means that step ran and found nothing. Only the input guard, the topic guard, the
        ingestion scan, and the leak check send their own events.
      </p>
    </div>
  )
}
