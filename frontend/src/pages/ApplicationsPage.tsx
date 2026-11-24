import { useEffect, useState } from "react"
import { CircleAlert, ExternalLink, Inbox } from "lucide-react"
import { Link } from "react-router"
import { ApiError, getApplications, putApplication } from "../api.ts"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx"
import { Badge } from "@/components/ui/badge.tsx"
import { Button, buttonVariants } from "@/components/ui/button.tsx"
import { Skeleton } from "@/components/ui/skeleton.tsx"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table.tsx"
import { ConfirmStep } from "../features/applications/Confirm.tsx"
import { STATUSES, confirmText, pipeline, rowName, statusLabel } from "../features/applications/tracker.ts"
import { safeLink } from "../features/courses/courses.ts"
import type { Application, ApplicationStatus } from "../types.ts"

type Load = { status: "loading" } | { status: "error"; message: string } | { status: "ok"; rows: Application[] }

function message(caught: unknown): string {
  return caught instanceof ApiError ? caught.message : "The API is not reachable."
}

/** Applications tracker (#22). A status change is saved only after Confirm. */
export function ApplicationsPage() {
  const [load, setLoad] = useState<Load>({ status: "loading" })
  const [attempt, setAttempt] = useState(0)
  const [pending, setPending] = useState<{ row: Application; to: ApplicationStatus } | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)

  useEffect(() => {
    let current = true
    getApplications()
      .then((body) => {
        if (current) setLoad({ status: "ok", rows: body.applications })
      })
      .catch((caught: unknown) => {
        if (current) setLoad({ status: "error", message: message(caught) })
      })
    return () => {
      current = false
    }
  }, [attempt])

  function confirm() {
    if (!pending) return
    setSaving(true)
    const { updated: _updated, ...row } = pending.row
    putApplication({ ...row, status: pending.to })
      .then((body) => {
        setLoad({ status: "ok", rows: body.applications })
        setPending(null)
        setSaveError(null)
      })
      .catch((caught: unknown) => setSaveError(message(caught)))
      .finally(() => setSaving(false))
  }

  const rows = load.status === "ok" ? [...load.rows].reverse() : []
  const counts = pipeline(rows)

  return (
    <section className="space-y-6">
      <div className="space-y-2">
        <h2 className="text-2xl font-semibold">Applications</h2>
        <p className="text-sm text-muted-foreground">
          One status per posting. Nothing changes until you confirm it. The copilot asks you the same way.
        </p>
      </div>

      {load.status === "loading" ? (
        <div role="status" className="space-y-2">
          <span className="sr-only">Loading applications</span>
          {[0, 1, 2].map((index) => (
            <Skeleton key={index} className="h-12 rounded-lg" />
          ))}
        </div>
      ) : load.status === "error" ? (
        <Alert variant="destructive">
          <CircleAlert />
          <AlertTitle>The applications could not be loaded.</AlertTitle>
          <AlertDescription>
            <p>{load.message}</p>
            <Button variant="outline" size="sm" onClick={() => {
              setLoad({ status: "loading" })
              setAttempt((value) => value + 1)
            }}>
              Try again
            </Button>
          </AlertDescription>
        </Alert>
      ) : rows.length === 0 ? (
        <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed p-10 text-center">
          <Inbox className="size-8 text-muted-foreground" aria-hidden />
          <p className="font-medium">Nothing tracked yet.</p>
          <p className="text-sm text-muted-foreground">Open a match and choose Save to tracker, or ask the copilot.</p>
          <Link to="/matches" className={buttonVariants({ variant: "outline" })}>
            Go to Matches
          </Link>
        </div>
      ) : (
        <>
          <ul aria-label="Pipeline" className="flex flex-wrap gap-2">
            {STATUSES.map((status) => (
              <li key={status}>
                <Badge variant="outline">
                  {statusLabel(status)} <span className="tabular-nums">{counts[status]}</span>
                </Badge>
              </li>
            ))}
          </ul>

          {pending ? (
            <div className="space-y-2">
              <ConfirmStep
                question={confirmText(pending.row, pending.row.status, pending.to)}
                busy={saving}
                onConfirm={confirm}
                onCancel={() => {
                  setPending(null)
                  setSaveError(null)
                }}
              />
              {saveError ? (
                <Alert variant="destructive">
                  <CircleAlert />
                  <AlertTitle>Not saved.</AlertTitle>
                  <AlertDescription>{saveError}</AlertDescription>
                </Alert>
              ) : null}
            </div>
          ) : null}

          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Posting</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="hidden sm:table-cell">Last change</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((row) => {
                const link = safeLink(row.url)
                const selectId = `status-${row.internship_id}`
                return (
                  <TableRow key={row.internship_id}>
                    <TableCell className="whitespace-normal">
                      <p className="font-medium">
                        {link ? (
                          <a href={link} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 underline-offset-4 hover:underline">
                            {row.title || row.internship_id} <ExternalLink className="size-3" aria-label="opens in a new tab" />
                          </a>
                        ) : (
                          row.title || row.internship_id
                        )}
                      </p>
                      <p className="text-muted-foreground">{[row.company, row.city].filter(Boolean).join(" · ")}</p>
                    </TableCell>
                    <TableCell>
                      <label htmlFor={selectId} className="sr-only">
                        Status of {rowName(row)}
                      </label>
                      <select
                        id={selectId}
                        className="h-8 rounded-md border border-input bg-background px-2 text-sm focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                        value={pending?.row.internship_id === row.internship_id ? pending.to : row.status}
                        disabled={saving}
                        onChange={(event) => {
                          const to = event.target.value as ApplicationStatus
                          setSaveError(null)
                          setPending(to === row.status ? null : { row, to })
                        }}
                      >
                        {STATUSES.map((status) => (
                          <option key={status} value={status}>
                            {statusLabel(status)}
                          </option>
                        ))}
                      </select>
                    </TableCell>
                    <TableCell className="hidden text-muted-foreground sm:table-cell">{row.updated ?? "—"}</TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </>
      )}
    </section>
  )
}
