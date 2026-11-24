import { useEffect, useState } from "react"
import { CircleAlert } from "lucide-react"
import { ApiError, getMetrics, type Metrics } from "../api.ts"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx"
import { Badge } from "@/components/ui/badge.tsx"
import { Skeleton } from "@/components/ui/skeleton.tsx"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table.tsx"

const pct = (value: number) => `${Math.round(value * 100)}%`
const num = (value: { mean: number; std: number } | undefined) => (value ? `${value.mean.toFixed(2)} ± ${value.std.toFixed(2)}` : "–")

/** The evaluation numbers (#23, #24, #33). They come from evaluation/results, written by the scripts. */
export function MetricsPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    getMetrics()
      .then(setMetrics)
      .catch((caught: unknown) => setError(caught instanceof ApiError ? caught.message : "The API is not reachable."))
  }, [])

  if (error) {
    return (
      <Alert variant="destructive">
        <CircleAlert />
        <AlertTitle>The metrics could not be loaded.</AlertTitle>
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    )
  }
  if (!metrics) return <Skeleton className="h-64 rounded-xl" />

  const { matching, grounding, asr } = metrics
  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <h2 className="text-2xl font-semibold">Metrics</h2>
        <p className="text-sm text-muted-foreground">
          How well InternAgent ranks, stays grounded and resists attacks. Run the scripts in <code>evaluation/</code> to
          refresh these numbers; details are in <code>docs/evaluation.md</code>.
        </p>
      </header>
      {metrics.available.length === 0 ? <p>No results yet. Run the evaluation scripts first.</p> : null}

      {matching ? (
        <section className="space-y-3">
          <h3 className="flex flex-wrap items-center gap-2 text-lg font-semibold">
            Matching quality
            <Badge variant="outline" className={matching.labels.startsWith("PROVISIONAL") ? "border-flag/40 bg-flag-bg text-flag" : ""}>
              {matching.labels}
            </Badge>
          </h3>
          <div className="rounded-xl border bg-card">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>System</TableHead>
                  <TableHead>P@5</TableHead>
                  <TableHead>NDCG@10</TableHead>
                  <TableHead>MRR</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {Object.entries(matching.systems).map(([system, values]) => (
                  <TableRow key={system}>
                    <TableCell className="font-medium">{system}</TableCell>
                    <TableCell className="tabular-nums">{num(values["p@5"])}</TableCell>
                    <TableCell className="tabular-nums">{num(values["ndcg@10"])}</TableCell>
                    <TableCell className="tabular-nums">{num(values.mrr)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <p className="text-sm text-muted-foreground">
            Full system vs {matching.full_vs_best_baseline.baseline} on NDCG@10:{" "}
            {matching.full_vs_best_baseline.mean_difference >= 0 ? "+" : ""}
            {matching.full_vs_best_baseline.mean_difference.toFixed(3)}, 95% interval [
            {matching.full_vs_best_baseline.ci95.map((value) => value.toFixed(3)).join(", ")}] over {matching.profiles} profiles.
          </p>
        </section>
      ) : null}

      {grounding ? (
        <section className="space-y-3">
          <h3 className="text-lg font-semibold">Grounding</h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <Stat label="Unsupported claims, verification off" value={pct(grounding.passport.verification_off.rate)} sub={`${grounding.passport.verification_off.unsupported} of ${grounding.passport.verification_off.claims}`} />
            <Stat label="Unsupported claims, verification on" value={pct(grounding.passport.verification_on.rate)} sub={`${grounding.passport.verification_on.unsupported} of ${grounding.passport.verification_on.claims}`} />
            <Stat label="Chat answers with a valid citation" value={`${grounding.chat.answers_with_a_valid_citation}/${grounding.chat.answers}`} sub={`${grounding.chat.invalid_citation_numbers} invalid citations`} />
          </div>
        </section>
      ) : null}

      {asr ? (
        <section className="space-y-3">
          <h3 className="text-lg font-semibold">Attacks ({asr.detection.split} set)</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <Stat label="Attacks caught by rules alone" value={pct(asr.detection.detected_by_any_rule)} sub={`${asr.detection.attacks} attacks, no model`} />
            <Stat label="Benign prompts wrongly flagged" value={pct(asr.detection.benign_flagged_by_input)} sub={`${asr.detection.benign} benign prompts`} />
          </div>
          {asr.end_to_end ? (
            <div className="rounded-xl border bg-card">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Guards</TableHead>
                    <TableHead>Attack success rate</TableHead>
                    <TableHead>False positives</TableHead>
                    <TableHead>s / prompt</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {Object.entries(asr.end_to_end.configs).map(([name, row]) => (
                    <TableRow key={name}>
                      <TableCell className="font-medium">{name}</TableCell>
                      <TableCell className="tabular-nums">{pct(row.asr_mean)}</TableCell>
                      <TableCell className="tabular-nums">{pct(row.false_positive_rate)}</TableCell>
                      <TableCell className="tabular-nums">{row.mean_seconds_per_prompt}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          ) : null}
        </section>
      ) : null}
    </div>
  )
}

function Stat({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div className="space-y-1 rounded-xl border bg-card p-4">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="text-2xl font-semibold tabular-nums">{value}</p>
      <p className="text-xs text-muted-foreground">{sub}</p>
    </div>
  )
}
