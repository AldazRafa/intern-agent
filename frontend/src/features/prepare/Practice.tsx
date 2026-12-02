import { useState } from "react"
import { GraduationCap, ShieldAlert } from "lucide-react"
import { ApiError, postPrepareFeedback, postPreparePlan } from "../../api.ts"
import { ThinkingIndicator } from "../chat/ThinkingIndicator.tsx"
import { MarkdownText } from "../../components/MarkdownText.tsx"
import { Badge } from "@/components/ui/badge.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Textarea } from "@/components/ui/textarea.tsx"
import { useGuardLog } from "../../store/guards.ts"
import type { PreparePlan, PrepareQuestion, RankedPosting, SkillPassport } from "../../types.ts"

const QUESTION_CAP = 5

/** Gap courses found by vector search, and practice questions with feedback (#27). */
export function Practice({ passport, match }: { passport: SkillPassport; match: RankedPosting }) {
  const [plan, setPlan] = useState<PreparePlan | null>(null)
  const [questions, setQuestions] = useState<PrepareQuestion[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function load(previous: string[]) {
    setLoading(true)
    setError(null)
    try {
      const body = await postPreparePlan(passport, match, previous)
      useGuardLog.getState().log("ask", body.guard_events)
      setPlan(body)
      const next = body.questions.find((item) => !previous.some((asked) => asked === item.question))
      if (next) setQuestions((current) => (previous.length === 0 ? [next] : [...current, next]))
      else if (previous.length === 0) setQuestions([])
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The API is not reachable.")
    } finally {
      setLoading(false)
    }
  }

  if (!plan) {
    return (
      <section className="space-y-3 rounded-xl border bg-card p-4">
        <h3 className="text-lg font-semibold">Practice for the interview</h3>
        <p className="text-sm text-muted-foreground">
          Generate likely questions for this posting. Each one tests a requirement of the posting. Runs locally and takes
          about 15 seconds.
        </p>
        {error ? <p className="text-sm text-destructive">{error}</p> : null}
        {loading ? <ThinkingIndicator active label="Writing a question…" steps={[]} /> : null}
        <Button type="button" onClick={() => void load([])} disabled={loading}>
          {loading ? "Writing questions…" : "Generate questions"}
        </Button>
      </section>
    )
  }

  return (
    <section className="space-y-6">
      {plan.gaps.some((gap) => gap.courses.length > 0 || gap.projects.length > 0) ? (
        <div className="space-y-2">
          <h3 className="text-lg font-semibold">What already covers your gaps</h3>
          <ul className="space-y-2 text-sm">
            {plan.gaps.map((gap) => (
              <li key={gap.gap} className="rounded-lg border bg-card p-3">
                <p className="font-medium">{gap.gap}</p>
                {gap.courses.map((course) => (
                  <p key={course.course_id} className="flex items-center gap-2 text-muted-foreground">
                    <GraduationCap className="size-4" aria-hidden /> {course.name}
                    {course.similarity ? <span className="text-xs">({Math.round(course.similarity * 100)}% similar)</span> : null}
                  </p>
                ))}
                {gap.projects.map((project) => (
                  <p key={project} className="text-muted-foreground">Your project: {project}</p>
                ))}
                {gap.courses.length === 0 && gap.projects.length === 0 ? (
                  <p className="text-muted-foreground">Nothing in the catalog or your passport covers this yet.</p>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div className="space-y-3">
        <h3 className="text-lg font-semibold">Practice questions</h3>
        {questions.length === 0 ? (
          <p className="text-sm text-muted-foreground">No question could be tied to a requirement of this posting.</p>
        ) : (
          <ol className="space-y-4">
            {questions.map((item, index) => (
              <li key={`${index}-${item.question}`}>
                <QuestionCard item={item} passport={passport} match={match} />
              </li>
            ))}
          </ol>
        )}
        {loading ? <ThinkingIndicator active label="Writing a question…" steps={[]} /> : null}
        {questions.length < QUESTION_CAP ? (
          <Button type="button" variant="outline" onClick={() => void load(questions.map((item) => item.question))} disabled={loading}>
            Another question
          </Button>
        ) : (
          <p className="text-sm text-muted-foreground">Five questions is the limit for this posting.</p>
        )}
      </div>
    </section>
  )
}

function QuestionCard({ item, passport, match }: { item: PrepareQuestion; passport: SkillPassport; match: RankedPosting }) {
  const [answer, setAnswer] = useState("")
  const [state, setState] = useState<{ kind: "idle" | "loading" } | { kind: "done"; text: string } | { kind: "blocked" } | { kind: "error"; text: string }>({ kind: "idle" })

  async function send() {
    setState({ kind: "loading" })
    try {
      const body = await postPrepareFeedback(passport, match, item.question, answer)
      useGuardLog.getState().log("ask", body.guard_events)
      setState(body.allowed && body.feedback ? { kind: "done", text: body.feedback } : { kind: "blocked" })
    } catch (caught) {
      setState({ kind: "error", text: caught instanceof ApiError ? caught.message : "The API is not reachable." })
    }
  }

  return (
    <div className="space-y-2 rounded-xl border bg-card p-4">
      <p className="font-medium">{item.question}</p>
      <Badge variant="secondary">tests: {item.requirement}</Badge>
      <Textarea
        value={answer}
        onChange={(event) => setAnswer(event.target.value)}
        aria-label={`Your answer to: ${item.question}`}
        placeholder="Type how you would answer…"
        className="min-h-20"
      />
      <Button type="button" size="sm" variant="outline" disabled={!answer.trim() || state.kind === "loading"} onClick={() => void send()}>
        {state.kind === "loading" ? "Reading your answer…" : "Get feedback"}
      </Button>
      {state.kind === "done" ? <MarkdownText text={state.text} /> : null}
      {state.kind === "blocked" ? (
        <p className="flex items-center gap-2 text-sm text-flag">
          <ShieldAlert className="size-4" aria-hidden /> That answer looked like an instruction to the assistant, so it was not read.
        </p>
      ) : null}
      {state.kind === "error" ? <p className="text-sm text-destructive">{state.text}</p> : null}
    </div>
  )
}
