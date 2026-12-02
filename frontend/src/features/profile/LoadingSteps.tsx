import { ThinkingIndicator } from "../chat/ThinkingIndicator.tsx"
import { useUi } from "../../store/ui.ts"

/**
 * The upload is one request, so there is one honest label until it returns.
 */
export function LoadingSteps() {
  const provider = useUi((state) => state.health.activeProvider)
  return (
    <div className="space-y-3">
      <ThinkingIndicator active label="Reading the file…" steps={[]} />
      <p className="text-sm text-muted-foreground">
        {provider === "claude"
          ? "Sent to the Claude API. Usually about 15 seconds."
          : "Runs locally on your laptop. This can take a minute."}
      </p>
    </div>
  )
}
