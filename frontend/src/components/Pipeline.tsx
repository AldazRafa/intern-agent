import { pipelineSteps, type Tone } from "../pipeline.ts"
import type { PipelineInput } from "../pipeline.ts"

const toneClass: Record<Tone, string> = {
  green: "border-emerald-300 bg-emerald-100 text-emerald-950",
  red: "border-red-300 bg-red-100 text-red-950",
  amber: "border-amber-300 bg-amber-100 text-amber-950",
  grey: "border-neutral-200 bg-neutral-100 text-neutral-500",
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
            {index < steps.length - 1 ? <span className="text-neutral-400">→</span> : null}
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
