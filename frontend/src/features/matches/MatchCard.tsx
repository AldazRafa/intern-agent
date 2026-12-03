import { ArrowRight, Check, GraduationCap } from "lucide-react"
import { Badge } from "@/components/ui/badge.tsx"
import { Button } from "@/components/ui/button.tsx"
import { ThinkingIndicator } from "../chat/ThinkingIndicator.tsx"
import type { RankedPosting } from "../../types.ts"
import type { ExplainStatus } from "../../store/session.ts"
import { ScoreBar } from "./ScoreBar.tsx"
import { percent, typeLabel } from "./score.ts"

const TOP_FITS = 2
const TOP_GAPS = 3

export function MatchCard({
  match,
  rank,
  explainStatus = "ready",
  onDetails,
  onPrepare,
  onRetry,
}: {
  match: RankedPosting
  rank: number
  explainStatus?: ExplainStatus
  onDetails: () => void
  onPrepare: () => void
  onRetry?: () => void
}) {
  const hint = match.course_hints[0]
  const moreFits = match.fits.length - TOP_FITS
  return (
    <article className="space-y-4 rounded-xl border bg-card p-5">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-lg font-semibold">
            <span className="mr-2 text-muted-foreground">{rank}.</span>
            {match.title}
          </h3>
          <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            {match.company} · {match.city}
            {typeLabel(match.type) ? <Badge variant="outline">{typeLabel(match.type)}</Badge> : null}
            {match.source.startsWith("fictional") ? <Badge variant="outline">Fictional posting</Badge> : null}
          </p>
        </div>
        <div className="w-28 shrink-0 space-y-1 text-right">
          <p className="text-3xl font-semibold tabular-nums" title={`Raw score ${match.score.toFixed(2)}`}>
            {percent(match.display_score)}
          </p>
          <ScoreBar value={match.display_score} />
        </div>
      </header>

      <div className="space-y-2 text-sm">
        <h4 className="font-medium">Why this match</h4>
        {explainStatus === "pending" ? (
          <ThinkingIndicator active label="Writing why it fits…" steps={[]} />
        ) : explainStatus === "error" ? (
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-muted-foreground">Couldn't explain this one</p>
            {onRetry ? (
              <Button type="button" variant="outline" size="sm" onClick={onRetry}>
                Retry
              </Button>
            ) : null}
          </div>
        ) : match.fits.length === 0 ? (
          <p className="text-muted-foreground">No checked reason for this match.</p>
        ) : (
          <ul className="explain-in space-y-1">
            {match.fits.slice(0, TOP_FITS).map((fit) => (
              <li key={`${fit.cite}-${fit.reason}`} className="flex items-start gap-2">
                <Check className="mt-0.5 size-4 shrink-0 text-allow" aria-label="Fits" />
                <span>
                  {fit.reason} <Badge variant="secondary">{fit.cite}</Badge>
                </span>
              </li>
            ))}
          </ul>
        )}
        {explainStatus === "ready" && moreFits > 0 ? (
          <p className="pl-6 text-muted-foreground">+{moreFits} more in details</p>
        ) : null}
        {explainStatus === "ready" && match.gaps.length > 0 ? (
          <p className="flex flex-wrap items-center gap-2">
            <span className="font-medium">Missing</span>
            {match.gaps.slice(0, TOP_GAPS).map((gap) => (
              <Badge key={gap} variant="outline" className="border-flag/40 bg-flag-bg text-flag">
                {gap}
              </Badge>
            ))}
            {match.gaps.length > TOP_GAPS ? (
              <span className="text-muted-foreground">+{match.gaps.length - TOP_GAPS}</span>
            ) : null}
          </p>
        ) : null}
        {explainStatus === "ready" && hint ? (
          <p className="flex items-start gap-2 text-muted-foreground">
            <GraduationCap className="mt-0.5 size-4 shrink-0" aria-hidden />
            <span>
              {hint.skill} is covered in {hint.course_name} <code className="text-xs">{hint.outcome_code}</code>
            </span>
          </p>
        ) : null}
      </div>

      <footer className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={onDetails}>
          Details
        </Button>
        <Button type="button" onClick={onPrepare}>
          Prepare <ArrowRight />
        </Button>
      </footer>
    </article>
  )
}
