import { useEffect, useState } from "react"

/** Live step while a request runs. Shared by chat, the passport, and prepare. */
export function ThinkingIndicator({ active, label, steps }: { active: boolean; label: string; steps: string[] }) {
  const [seconds, setSeconds] = useState(0)
  const [open, setOpen] = useState(false)
  useEffect(() => {
    if (!active) return
    const timer = window.setInterval(() => setSeconds((value) => value + 1), 1000)
    return () => window.clearInterval(timer)
  }, [active])

  if (!active) {
    if (steps.length === 0) return null
    return (
      <div className="text-xs text-muted-foreground">
        <button type="button" className="underline-offset-2 hover:underline" onClick={() => setOpen((value) => !value)}>
          {steps.length} {steps.length === 1 ? "step" : "steps"}
        </button>
        {open ? (
          <ol className="mt-1 space-y-0.5">
            {steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        ) : null}
      </div>
    )
  }

  return (
    <div role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
      <img src="/logo-mark.png" alt="" width={16} height={16} className="size-4 shrink-0 animate-[spin_8s_linear_infinite] motion-reduce:animate-none" />
      <span key={label} className="thinking-label motion-safe:animate-[thinking-in_180ms_ease-out]">
        {label}
      </span>
      <span className="tabular-nums">· {seconds}s</span>
    </div>
  )
}
