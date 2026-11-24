import { Check } from "lucide-react"
import { NavLink } from "react-router"
import { cn } from "cn"
import { STEPS, stepDone, type StepId } from "../nav.ts"
import { useSession } from "../store/session.ts"

/** The four steps of the flow. Steps are links, never locked. */
export function Stepper() {
  const hasPassport = useSession((state) => state.passport !== null)
  const hasYear = useSession((state) => state.courseYear !== null)
  const matchCount = useSession((state) => state.matches.length)
  const hasChosenMatch = useSession((state) => state.matches.some((match) => match.id === state.selectedMatchId))
  return (
    <nav aria-label="Steps">
      <ol className="flex items-center gap-2">
        {STEPS.map((step, index) => {
          const done = stepDone(step.id as StepId, { hasPassport, hasYear, matchCount, hasChosenMatch })
          return (
            <li key={step.id} className="flex items-center gap-2">
              {index > 0 ? <span aria-hidden className="h-px w-4 bg-border lg:w-8" /> : null}
              <NavLink
                to={step.path}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2 rounded-full px-2 py-1 text-sm font-medium text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50",
                    isActive && "bg-accent text-accent-foreground hover:text-accent-foreground",
                  )
                }
              >
                <span
                  className={cn(
                    "flex size-5 items-center justify-center rounded-full border text-xs",
                    done && "border-brand bg-brand text-brand-foreground",
                  )}
                >
                  {done ? <Check className="size-3" aria-label="done" /> : index + 1}
                </span>
                <span className="hidden md:inline">{step.label}</span>
              </NavLink>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
