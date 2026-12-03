import { useState } from "react"
import { CircleAlert, TriangleAlert } from "lucide-react"
import { Link, useNavigate } from "react-router"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx"
import { buttonVariants } from "@/components/ui/button.tsx"
import { Skeleton } from "@/components/ui/skeleton.tsx"
import { MatchCard } from "../features/matches/MatchCard.tsx"
import { MatchDetail } from "../features/matches/MatchDetail.tsx"
import { MatchFilterBar } from "../features/matches/MatchFilterBar.tsx"
import { ThinkingIndicator } from "../features/chat/ThinkingIndicator.tsx"
import { rankMatches, retryExplanation } from "../features/matches/rank.ts"
import { describeRanking, droppedReasonCount, findMatch, sameSettings } from "../features/matches/score.ts"
import { useSession } from "../store/session.ts"

export function MatchesPage() {
  const passport = useSession((state) => state.passport)
  const matches = useSession((state) => state.matches)
  const events = useSession((state) => state.matchEvents)
  const filters = useSession((state) => state.filters)
  const rankedWith = useSession((state) => state.rankedWith)
  const status = useSession((state) => state.matchesStatus)
  const explainStatus = useSession((state) => state.explainStatus)
  const error = useSession((state) => state.matchesError)
  const selectMatch = useSession((state) => state.selectMatch)
  const [detailId, setDetailId] = useState<string | null>(null)
  const navigate = useNavigate()

  if (!passport) {
    return (
      <section className="space-y-4">
        <h2 className="text-2xl font-semibold">Matches</h2>
        <p className="text-muted-foreground">Matches are ranked against your passport. Build one first.</p>
        <Link to="/profile" className={buttonVariants()}>
          Go to Profile
        </Link>
      </section>
    )
  }

  function prepare(id: string) {
    selectMatch(id)
    void navigate("/prepare")
  }

  const loading = status === "loading"
  const dropped = droppedReasonCount(events)
  const changed = rankedWith !== null && !sameSettings(filters, rankedWith)

  return (
    <section className="space-y-6">
      <div className="space-y-1">
        <h2 className="text-2xl font-semibold">Matches</h2>
        <p className="text-sm text-muted-foreground">
          Collected Adzuna and Jooble postings, ranked against your passport. Score = 0.40 skills + 0.25 semantic + 0.10
          experience. Saved preferences also add 0.15 for your field and 0.10 for your city.
        </p>
      </div>

      <MatchFilterBar
        loading={loading}
        label={rankedWith ? "Rank again" : "Rank matches"}
        onRank={() => void rankMatches()}
      />

      {error ? (
        <Alert variant="destructive">
          <CircleAlert />
          <AlertTitle>The ranking failed.</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {loading ? (
        <div className="space-y-3">
          <ThinkingIndicator active label="Ranking internships…" steps={[]} />
          {[0, 1, 2].map((index) => (
            <Skeleton key={index} className="h-40 rounded-xl" />
          ))}
        </div>
      ) : rankedWith ? (
        <>
          <p className="text-sm text-muted-foreground">
            Showing {matches.length} for: {describeRanking(rankedWith)}.
            {changed ? " The filters changed. Rank again to apply them." : null}
          </p>
          {dropped > 0 ? (
            <Alert className="border-flag/40 bg-flag-bg text-flag">
              <TriangleAlert />
              <AlertTitle>
                {dropped} {dropped === 1 ? "reason was" : "reasons were"} dropped because{" "}
                {dropped === 1 ? "it" : "they"} did not cite the passport.
              </AlertTitle>
            </Alert>
          ) : null}
          {matches.length === 0 ? (
            <p>No posting matches these filters. Change them and rank again.</p>
          ) : (
            <ol className="space-y-3">
              {matches.map((match, index) => (
                <li key={match.id}>
                  <MatchCard
                    match={match}
                    rank={index + 1}
                    explainStatus={explainStatus[match.id] ?? (status === "explaining" ? "pending" : "ready")}
                    onDetails={() => setDetailId(match.id)}
                    onPrepare={() => prepare(match.id)}
                    onRetry={() => void retryExplanation(match.id)}
                  />
                </li>
              ))}
            </ol>
          )}
        </>
      ) : (
        <p className="text-muted-foreground">Pick filters if you want, then rank.</p>
      )}

      <MatchDetail
        match={findMatch(matches, detailId)}
        onClose={() => setDetailId(null)}
        onPrepare={() => detailId && prepare(detailId)}
      />
    </section>
  )
}
