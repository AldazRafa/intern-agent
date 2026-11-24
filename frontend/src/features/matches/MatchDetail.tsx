import { MarkdownText } from "../../components/MarkdownText.tsx"
import { Button } from "@/components/ui/button.tsx"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet.tsx"
import type { RankedPosting } from "../../types.ts"
import { ScoreBar } from "./ScoreBar.tsx"
import { percent, scoreParts } from "./score.ts"

/** Everything behind one score, in a panel from the right. */
export function MatchDetail({
  match,
  onClose,
  onPrepare,
}: {
  match: RankedPosting | null
  onClose: () => void
  onPrepare: () => void
}) {
  return (
    <Sheet open={match !== null} onOpenChange={(open) => (open ? undefined : onClose())}>
      <SheetContent className="w-full overflow-y-auto data-[side=right]:sm:max-w-md">
        {match ? (
          <>
            <SheetHeader>
              <SheetTitle className="text-lg">{match.title}</SheetTitle>
              <SheetDescription>
                {match.company} · {match.city}
              </SheetDescription>
            </SheetHeader>
            <div className="space-y-6 px-4 pb-6">
              <section className="space-y-3">
                <div className="flex items-baseline justify-between">
                  <h4 className="font-semibold">Score</h4>
                  <p className="text-2xl font-semibold tabular-nums">{percent(match.display_score)}</p>
                </div>
                <ul className="space-y-2">
                  {scoreParts(match.breakdown).map((part) => (
                    <li key={part.id} className="space-y-1">
                      <div className="flex justify-between">
                        <span>
                          {part.label} <span className="text-muted-foreground">× {part.weight.toFixed(2)}</span>
                        </span>
                        <span className="tabular-nums">{part.scored ? percent(part.value) : "not scored yet"}</span>
                      </div>
                      <ScoreBar value={part.scored ? part.value : 0} />
                    </li>
                  ))}
                </ul>
                <p className="text-muted-foreground">
                  The percent is the weighted total divided by the highest total possible today. Raw score{" "}
                  {match.score.toFixed(2)}.
                </p>
              </section>

              <section className="space-y-2">
                <h4 className="font-semibold">Why it fits</h4>
                {match.fits.length === 0 ? (
                  <p className="text-muted-foreground">No checked reason.</p>
                ) : (
                  <ul className="space-y-3">
                    {match.fits.map((fit) => (
                      <li key={`${fit.cite}-${fit.reason}`} className="space-y-1">
                        <MarkdownText text={fit.reason} />
                        <blockquote className="border-l-2 border-brand pl-3 text-muted-foreground">
                          From the passport: {fit.cite}
                        </blockquote>
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              <section className="space-y-2">
                <h4 className="font-semibold">What is missing</h4>
                {match.gaps.length === 0 ? (
                  <p className="text-muted-foreground">No missing requirement.</p>
                ) : (
                  <ul className="list-disc space-y-1 pl-5">
                    {match.gaps.map((gap) => (
                      <li key={gap}>{gap}</li>
                    ))}
                  </ul>
                )}
              </section>

              {match.course_hints.length > 0 ? (
                <section className="space-y-2">
                  <h4 className="font-semibold">Courses that cover a gap</h4>
                  <ul className="space-y-1">
                    {match.course_hints.map((hint) => (
                      <li key={`${hint.skill}-${hint.course_id}-${hint.outcome_code}`}>
                        <span className="font-medium">{hint.skill}</span>: {hint.course_name}{" "}
                        <code className="text-xs text-muted-foreground">{hint.outcome_code}</code>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}

              <Button type="button" className="w-full" onClick={onPrepare}>
                Prepare for this role
              </Button>
            </div>
          </>
        ) : null}
      </SheetContent>
    </Sheet>
  )
}
