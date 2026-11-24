import { GraduationCap, TrainFront } from "lucide-react"
import { Link } from "react-router"
import { buttonVariants } from "@/components/ui/button.tsx"
import { Input } from "@/components/ui/input.tsx"
import { percent, findMatch } from "../features/matches/score.ts"
import { checklist, gapPlan, progress } from "../features/prepare/plan.ts"
import { Practice } from "../features/prepare/Practice.tsx"
import { useSession } from "../store/session.ts"

export function PreparePage() {
  const match = useSession((state) => findMatch(state.matches, state.selectedMatchId))
  const done = useSession((state) => (match ? state.prepareDone[match.id] : undefined)) ?? []
  const toggle = useSession((state) => state.togglePrepare)
  const passport = useSession((state) => state.passport)

  if (!match) {
    return (
      <section className="space-y-4">
        <h2 className="text-2xl font-semibold">Prepare</h2>
        <p className="text-muted-foreground">Pick a match to prepare for. This step is built from that match.</p>
        <Link to="/matches" className={buttonVariants()}>
          Go to Matches
        </Link>
      </section>
    )
  }

  const gaps = gapPlan(match)
  const items = checklist(match)

  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <h2 className="text-2xl font-semibold">Prepare for {match.title}</h2>
        <p className="text-sm text-muted-foreground">
          {match.company} · {match.city} · {percent(match.display_score)} match ·{" "}
          <Link to="/matches" className="underline">
            pick another
          </Link>
        </p>
      </header>

      <section className="space-y-3">
        <h3 className="text-lg font-semibold">Close the gaps</h3>
        {gaps.length === 0 ? (
          <p className="text-muted-foreground">This posting has no requirement that is missing from your passport.</p>
        ) : (
          <>
            <p className="text-sm text-muted-foreground">
              {progress(done, gaps.map((row) => `plan:${row.gap}`))}. Tick a gap when you have a plan for it.
            </p>
            <ul className="space-y-2">
              {gaps.map((row) => (
                <li key={row.gap}>
                  <Tick id={`plan:${row.gap}`} matchId={match.id} done={done} toggle={toggle}>
                    <span className="font-medium">{row.gap}</span>
                    {row.courses.length > 0 ? (
                      row.courses.map((course) => (
                        <span key={`${course.course_id}-${course.outcome_code}`} className="flex items-start gap-2 text-sm text-muted-foreground">
                          <GraduationCap className="mt-0.5 size-4 shrink-0" aria-hidden />
                          <span>
                            Covered in {course.course_name} <code className="text-xs">{course.outcome_code}</code>
                          </span>
                        </span>
                      ))
                    ) : (
                      <span className="text-sm text-muted-foreground">
                        No CTAI course covers this yet. A small project of your own would show it.
                      </span>
                    )}
                  </Tick>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>

      <section className="space-y-3">
        <h3 className="text-lg font-semibold">Interview checklist</h3>
        <p className="text-sm text-muted-foreground">
          {progress(done, items.map((item) => item.id))}. A fixed list built from this match.
        </p>
        <ul className="space-y-2">
          {items.map((item) => (
            <li key={item.id}>
              <Tick id={item.id} matchId={match.id} done={done} toggle={toggle}>
                {item.text}
              </Tick>
            </li>
          ))}
        </ul>
      </section>

      {passport ? <Practice passport={passport} match={match} /> : null}

      <section className="space-y-3 rounded-xl border border-dashed p-4">
        <h3 className="flex items-center gap-2 text-lg font-semibold">
          <TrainFront className="size-5" aria-hidden /> Trip to the interview
        </h3>
        <p className="text-sm text-muted-foreground">
          Real train connections to {match.city} come in a later version. Nothing is planned here yet.
        </p>
        <div className="flex flex-wrap gap-2">
          <Input disabled aria-label="From station" placeholder="From station" className="max-w-48" />
          <Input disabled aria-label="Interview time" placeholder="Interview time" className="max-w-48" />
        </div>
      </section>
    </div>
  )
}

function Tick({
  id,
  matchId,
  done,
  toggle,
  children,
}: {
  id: string
  matchId: string
  done: string[]
  toggle: (matchId: string, item: string) => void
  children: React.ReactNode
}) {
  return (
    <label className="flex cursor-pointer items-start gap-3 rounded-lg border bg-card p-3 has-checked:border-brand focus-within:ring-3 focus-within:ring-ring/50">
      <input
        type="checkbox"
        checked={done.includes(id)}
        onChange={() => toggle(matchId, id)}
        className="mt-1 size-4 accent-(--brand)"
      />
      <span className="flex flex-col gap-1">{children}</span>
    </label>
  )
}
