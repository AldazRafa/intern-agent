import { useEffect, useState } from "react"
import { Check, LoaderCircle } from "lucide-react"
import { cn } from "cn"
import { useUi } from "../../store/ui.ts"

const STEPS = [
  "Reading the file",
  "Scanning for planted instructions",
  "Extracting skills",
  "Checking every quote against the CV",
]
const STEP_MS = 7000

/**
 * The upload is one request, so the API sends no progress. The steps move on
 * a timer as a hint and the last one stays active until the answer arrives.
 */
export function LoadingSteps() {
  const [active, setActive] = useState(0)
  const provider = useUi((state) => state.health.activeProvider)
  useEffect(() => {
    const timer = setInterval(() => setActive((step) => Math.min(step + 1, STEPS.length - 1)), STEP_MS)
    return () => clearInterval(timer)
  }, [])
  return (
    <div role="status" className="space-y-4">
      <ol className="space-y-3">
        {STEPS.map((label, index) => (
          <li
            key={label}
            className={cn("flex items-center gap-3", index > active && "text-muted-foreground")}
          >
            {index < active ? (
              <Check className="size-4 text-brand" aria-hidden />
            ) : index === active ? (
              <LoaderCircle className="size-4 animate-spin text-brand motion-reduce:animate-none" aria-hidden />
            ) : (
              <span className="size-4 rounded-full border" aria-hidden />
            )}
            <span className={cn(index === active && "font-medium")}>{label}</span>
          </li>
        ))}
      </ol>
      <p className="text-sm text-muted-foreground">
        {provider === "claude"
          ? "Sent to the Claude API. Usually about 15 seconds."
          : "Runs locally on your laptop. This can take a minute."}
      </p>
    </div>
  )
}
