import { useEffect, useState } from "react"
import { CircleAlert, CircleCheck } from "lucide-react"
import { ApiError, getPreferences, putPreferences } from "../api.ts"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Skeleton } from "@/components/ui/skeleton.tsx"
import { Switch } from "@/components/ui/switch.tsx"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group.tsx"
import { EMPTY, WIZARD_STEPS, label, onlyChoices, stepComplete } from "../features/onboarding/wizard.ts"
import type { Preferences } from "../types.ts"

type Load = { status: "loading" } | { status: "error"; message: string } | { status: "ok"; choices: Record<string, string[]> }

function message(caught: unknown): string {
  return caught instanceof ApiError ? caught.message : "The API is not reachable."
}

/** Intent Builder (#11): fixed choices only, saved through PUT /preferences. */
export function OnboardingPage() {
  const [load, setLoad] = useState<Load>({ status: "loading" })
  const [answers, setAnswers] = useState<Preferences>(EMPTY)
  const [index, setIndex] = useState(0)
  const [save, setSave] = useState<{ status: "idle" | "saving" | "saved" } | { status: "error"; message: string }>({ status: "idle" })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let current = true
    getPreferences()
      .then((body) => {
        if (!current) return
        setLoad({ status: "ok", choices: body.choices })
        if (body.preferences) setAnswers(onlyChoices(body.preferences, body.choices))
      })
      .catch((caught: unknown) => {
        if (current) setLoad({ status: "error", message: message(caught) })
      })
    return () => {
      current = false
    }
  }, [attempt])

  const step = WIZARD_STEPS[index]
  const last = index === WIZARD_STEPS.length - 1
  const ready = stepComplete(answers, index)

  function edit(next: Partial<Preferences>) {
    setAnswers((previous) => ({ ...previous, ...next }))
    setSave({ status: "idle" })
  }

  function submit() {
    setSave({ status: "saving" })
    putPreferences(answers)
      .then(() => setSave({ status: "saved" }))
      .catch((caught: unknown) => setSave({ status: "error", message: message(caught) }))
  }

  return (
    <section className="max-w-2xl space-y-6">
      <div className="space-y-2">
        <h2 className="text-2xl font-semibold">Your preferences</h2>
        <p className="text-sm text-muted-foreground">Four short questions. You only pick from lists, nothing is typed.</p>
      </div>

      {load.status === "loading" ? (
        <div role="status" className="space-y-3">
          <span className="sr-only">Loading the questions</span>
          <Skeleton className="h-6 w-64" />
          <Skeleton className="h-10 rounded-lg" />
        </div>
      ) : load.status === "error" ? (
        <Alert variant="destructive">
          <CircleAlert />
          <AlertTitle>The questions could not be loaded.</AlertTitle>
          <AlertDescription>
            <p>{load.message}</p>
            <Button variant="outline" size="sm" onClick={() => setAttempt((value) => value + 1)}>
              Try again
            </Button>
          </AlertDescription>
        </Alert>
      ) : (
        <form
          className="space-y-6"
          onSubmit={(event) => {
            event.preventDefault()
            if (!ready) return
            if (last) submit()
            else setIndex(index + 1)
          }}
        >
          <p className="text-sm text-muted-foreground" aria-live="polite">
            Step {index + 1} of {WIZARD_STEPS.length}
          </p>
          <fieldset className="space-y-3">
            <legend className="text-lg font-medium">{step.title}</legend>
            <p className="text-sm text-muted-foreground">{step.hint}</p>
            <ToggleGroup
              type="multiple"
              variant="outline"
              aria-label={step.title}
              className="flex-wrap"
              value={answers[step.field]}
              onValueChange={(value: string[]) => edit({ [step.field]: value })}
            >
              {(load.choices[step.field] ?? []).map((value) => (
                <ToggleGroupItem key={value} value={value}>
                  {label(value)}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </fieldset>

          {step.field === "locations" ? (
            <label className="flex items-center gap-3 text-sm">
              <Switch checked={answers.remote_ok} onCheckedChange={(remote_ok) => edit({ remote_ok })} />
              Remote work is fine too
            </label>
          ) : null}

          {last ? (
            <fieldset className="space-y-3">
              <legend className="font-medium">When can you start?</legend>
              <ToggleGroup
                type="single"
                variant="outline"
                aria-label="Start window"
                value={answers.start_window ?? ""}
                onValueChange={(value: string) => edit({ start_window: value || null })}
              >
                {(load.choices.start_window ?? []).map((value) => (
                  <ToggleGroupItem key={value} value={value}>
                    {label(value)}
                  </ToggleGroupItem>
                ))}
              </ToggleGroup>
            </fieldset>
          ) : null}

          <div className="flex gap-2">
            <Button type="button" variant="outline" disabled={index === 0} onClick={() => setIndex(index - 1)}>
              Back
            </Button>
            <Button type="submit" disabled={!ready || save.status === "saving"}>
              {last ? (save.status === "saving" ? "Saving…" : "Save preferences") : "Next"}
            </Button>
          </div>

          {save.status === "saved" ? (
            <Alert>
              <CircleCheck />
              <AlertTitle>Preferences saved.</AlertTitle>
            </Alert>
          ) : save.status === "error" ? (
            <Alert variant="destructive">
              <CircleAlert />
              <AlertTitle>The preferences were not saved.</AlertTitle>
              <AlertDescription>{save.message}</AlertDescription>
            </Alert>
          ) : null}
        </form>
      )}
    </section>
  )
}
