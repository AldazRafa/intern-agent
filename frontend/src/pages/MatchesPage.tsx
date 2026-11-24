import { useState } from "react"
import { ApiError, postMatches } from "../api.ts"
import { EventList } from "../components/EventList.tsx"
import { MarkdownText } from "../components/MarkdownText.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card.tsx"
import { useSession } from "../store/session.ts"
import type { SkillPassport } from "../types.ts"

function percent(value: number): string {
  return `${Math.round(value * 100)}%`
}

/** A ranking belongs to the passport it was asked for. A late answer for an old one is dropped. */
function stale(passport: SkillPassport): boolean {
  return useSession.getState().passport !== passport
}

export function MatchesPage() {
  const passport = useSession((state) => state.passport)
  const matches = useSession((state) => state.matches)
  const events = useSession((state) => state.matchEvents)
  const setMatches = useSession((state) => state.setMatches)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function onRank() {
    if (!passport) return
    setLoading(true)
    setError(null)
    try {
      const response = await postMatches(passport)
      if (stale(passport)) return
      setMatches(response.matches, response.guard_events)
    } catch (caught) {
      if (stale(passport)) return
      setMatches([], [])
      setError(caught instanceof ApiError ? caught.message : "The match request failed.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Matches</h2>
        <p className="text-sm text-muted-foreground">
          Rank the fictional starter postings against the passport on this page.
        </p>
      </div>
      {passport ? (
        <Button type="button" onClick={onRank} disabled={loading}>
          {loading ? "Ranking…" : "Rank matches"}
        </Button>
      ) : (
        <p className="text-sm">Build a passport first.</p>
      )}
      {error ? <p className="text-sm text-destructive">{error}</p> : null}
      <div className="grid gap-3">
        {matches.map((match) => (
          <Card key={match.id}>
            <CardHeader>
              <CardTitle>{match.title}</CardTitle>
              <p className="text-sm text-muted-foreground">
                {match.company} · {match.city}
              </p>
              <p className="text-2xl font-semibold">{percent(match.display_score)}</p>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <p>
                Raw score {match.score.toFixed(2)}. Skills {percent(match.breakdown.skills)}, semantic{" "}
                {percent(match.breakdown.semantic)}, experience {percent(match.breakdown.experience)},
                interests {percent(match.breakdown.interests)}, location {percent(match.breakdown.location)}.
              </p>
              <div>
                <p className="font-medium">Fits</p>
                {match.fits.length === 0 ? (
                  <p className="text-muted-foreground">No checked reason.</p>
                ) : (
                  <ul className="space-y-2">
                    {match.fits.map((fit) => (
                      <li key={`${fit.cite}-${fit.reason}`}>
                        <MarkdownText text={fit.reason} />
                        <p className="text-muted-foreground">({fit.cite})</p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div>
                <p className="font-medium">Gaps</p>
                {match.gaps.length === 0 ? (
                  <p className="text-muted-foreground">No missing requirement.</p>
                ) : (
                  <ul className="space-y-2">
                    {match.gaps.map((gap) => (
                      <li key={gap}>
                        <MarkdownText text={gap} />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              {match.course_hints.length > 0 ? (
                <div>
                  <p className="font-medium">Course hints</p>
                  <ul className="list-disc pl-5">
                    {match.course_hints.map((hint) => (
                      <li key={`${hint.skill}-${hint.course_id}-${hint.outcome_code}`}>
                        {hint.skill}: {hint.course_name} ({hint.outcome_code})
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </CardContent>
          </Card>
        ))}
      </div>
      {events.length > 0 ? <EventList events={events} /> : null}
    </section>
  )
}
