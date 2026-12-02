import { ShieldAlert, TriangleAlert } from "lucide-react"
import { Link } from "react-router"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx"
import { Badge } from "@/components/ui/badge.tsx"
import { buttonVariants } from "@/components/ui/button.tsx"
import type { GuardEvent, SkillPassport } from "../../types.ts"
import { CvSection } from "./CvSection.tsx"
import { droppedClaims, inputBlocked, removedLineCount, sectionsUnavailable } from "./evidence.ts"
import { SkillChips } from "./SkillChips.tsx"

const WARN = "border-flag/40 bg-flag-bg text-flag *:data-[slot=alert-description]:text-flag"

function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? "" : "s"}`
}

function join(parts: (string | null)[]): string {
  return parts.filter(Boolean).join(" · ")
}

function dateRange(start: string | null, end: string | null): string {
  return [start, end].filter(Boolean).join(" – ")
}

export function PassportView({
  passport,
  events,
  onReplace,
}: {
  passport: SkillPassport
  events: GuardEvent[]
  onReplace: (file: File) => void
}) {
  const dropped = droppedClaims(events)
  const removed = removedLineCount(events)
  const emptyText = sectionsUnavailable(events) ? "Sections unavailable for this CV." : "None were found."

  return (
    <div className="space-y-10">
      <header className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <h2 className="text-2xl font-semibold">Skill Passport</h2>
            <p className="text-xs text-muted-foreground">{passport.student_id}</p>
          </div>
        <label className={buttonVariants({ variant: "outline", className: "cursor-pointer focus-within:ring-3 focus-within:ring-ring/50" })}>
          Replace CV
          <input
            type="file"
            accept=".pdf,.txt,application/pdf,text/plain"
            className="sr-only"
            onChange={(event) => {
              const file = event.target.files?.[0]
              event.target.value = ""
              if (file) onReplace(file)
            }}
          />
        </label>
        </div>
        <PassportStats passport={passport} />
      </header>

      {removed > 0 || inputBlocked(events) ? (
        <Alert className={WARN}>
          <ShieldAlert />
          <AlertTitle>This file contained text that looked like instructions to the assistant.</AlertTitle>
          <AlertDescription>
            {removed > 0 ? `${plural(removed, "line")} removed before reading. ` : null}
            {inputBlocked(events) ? "A part of the file was not read. " : null}
            The rest of the CV was used as normal.
          </AlertDescription>
        </Alert>
      ) : null}

      {dropped.length > 0 ? (
        <Alert className={WARN}>
          <TriangleAlert />
          <AlertTitle>
            {plural(dropped.length, "claim")} dropped because it could not be checked against the CV.
          </AlertTitle>
          <AlertDescription>
            <details>
              <summary className="cursor-pointer">Details</summary>
              <ul className="mt-1 list-disc pl-5">
                {dropped.map((detail, index) => (
                  <li key={`${index}-${detail}`}>{detail}</li>
                ))}
              </ul>
            </details>
          </AlertDescription>
        </Alert>
      ) : null}

      {passport.summary ? <p>{passport.summary}</p> : null}

      <section className="space-y-3">
        <h3 className="text-lg font-semibold tracking-tight">Skills</h3>
        {passport.skills.length === 0 ? (
          <p className="text-sm text-muted-foreground">No skill could be verified in this file.</p>
        ) : (
          <>
            <p className="text-sm text-muted-foreground">Select a skill to see the quote behind it.</p>
            <SkillChips skills={passport.skills} />
          </>
        )}
      </section>

      <CvSection
        title="Education"
        empty={emptyText}
        rows={passport.education.map((item) => ({
          key: `${item.institution}-${item.degree}-${item.excerpt}`,
          title: item.degree,
          meta: join([item.institution, item.field, dateRange(item.start, item.end)]),
          excerpt: item.excerpt,
        }))}
      />
      <CvSection
        title="Projects"
        empty={emptyText}
        rows={passport.projects.map((item) => ({
          key: `${item.title}-${item.excerpt}`,
          title: item.title,
          meta: item.description ?? "",
          excerpt: item.excerpt,
          body:
            item.technologies.length > 0 ? (
              <div className="flex flex-wrap gap-1">
                {item.technologies.map((name) => (
                  <Badge key={name} variant="secondary">
                    {name}
                  </Badge>
                ))}
              </div>
            ) : undefined,
        }))}
      />
      <CvSection
        title="Experience"
        empty={emptyText}
        rows={passport.experience.map((item) => ({
          key: `${item.organization}-${item.role ?? ""}-${item.excerpt}`,
          title: item.organization,
          meta: join([item.role, dateRange(item.start, item.end)]),
          excerpt: item.excerpt,
          body: item.description ? <p className="text-sm">{item.description}</p> : undefined,
        }))}
      />

      <div className="flex justify-end">
        <Link
          to="/courses"
          className={buttonVariants({ className: "bg-brand! text-brand-foreground! hover:bg-brand/90!" })}
        >
          Continue to Courses
        </Link>
      </div>
    </div>
  )
}

function PassportStats({ passport }: { passport: SkillPassport }) {
  const stats = [
    ["Skills", passport.skills.length],
    ["Education", passport.education.length],
    ["Projects", passport.projects.length],
    ["Experience", passport.experience.length],
  ] as const
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {stats.map(([label, count]) => (
        <div key={label} className="rounded-xl border bg-card px-4 py-3 shadow-[0_1px_2px_0_rgb(0_0_0/0.04)] dark:shadow-none">
          <p className="text-2xl font-semibold tabular-nums tracking-tight">{count}</p>
          <p className="text-xs text-muted-foreground">{label}</p>
        </div>
      ))}
    </div>
  )
}
