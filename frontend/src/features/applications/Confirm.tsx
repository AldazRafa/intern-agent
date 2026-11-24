import { useEffect, useRef, useState } from "react"
import { CircleAlert, CircleCheck } from "lucide-react"
import { Link } from "react-router"
import { ApiError, putApplication } from "../../api.ts"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx"
import { Button } from "@/components/ui/button.tsx"
import type { RankedPosting } from "../../types.ts"
import { confirmText, fromMatch } from "./tracker.ts"

/** The approval step: nothing is saved until the student clicks Confirm. */
export function ConfirmStep({
  question,
  busy,
  onConfirm,
  onCancel,
}: {
  question: string
  busy: boolean
  onConfirm: () => void
  onCancel: () => void
}) {
  const confirm = useRef<HTMLButtonElement>(null)
  useEffect(() => confirm.current?.focus(), [question])
  return (
    <div role="group" aria-label="Confirm the change" className="space-y-3 rounded-lg border border-brand/40 p-4">
      <p className="text-sm font-medium">{question}</p>
      <div className="flex gap-2">
        <Button ref={confirm} type="button" size="sm" disabled={busy} onClick={onConfirm}>
          {busy ? "Saving…" : "Confirm"}
        </Button>
        <Button type="button" size="sm" variant="outline" disabled={busy} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  )
}

/** "Save to tracker" on a match, with the same confirm step. */
export function TrackButton({ match }: { match: RankedPosting }) {
  const [state, setState] = useState<{ step: "idle" | "confirm" | "saving" | "saved" } | { step: "error"; message: string }>({ step: "idle" })
  const row = fromMatch(match)

  if (state.step === "saved") {
    return (
      <Alert>
        <CircleCheck />
        <AlertTitle>Saved to your tracker.</AlertTitle>
        <AlertDescription>
          <Link to="/applications" className="underline underline-offset-4">
            Open Applications
          </Link>
        </AlertDescription>
      </Alert>
    )
  }
  if (state.step === "confirm" || state.step === "saving") {
    return (
      <ConfirmStep
        question={confirmText(row, null, "saved")}
        busy={state.step === "saving"}
        onCancel={() => setState({ step: "idle" })}
        onConfirm={() => {
          setState({ step: "saving" })
          putApplication(row)
            .then(() => setState({ step: "saved" }))
            .catch((caught: unknown) =>
              setState({ step: "error", message: caught instanceof ApiError ? caught.message : "The API is not reachable." }),
            )
        }}
      />
    )
  }
  return (
    <div className="space-y-2">
      <Button type="button" variant="outline" className="w-full" onClick={() => setState({ step: "confirm" })}>
        Save to tracker
      </Button>
      {state.step === "error" ? (
        <Alert variant="destructive">
          <CircleAlert />
          <AlertTitle>Not saved.</AlertTitle>
          <AlertDescription>{state.message}</AlertDescription>
        </Alert>
      ) : null}
    </div>
  )
}
