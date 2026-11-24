import { useState, type FormEvent, type ReactNode } from "react"
import { ApiError, postPassport } from "../api.ts"
import { Button } from "@/components/ui/button.tsx"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card.tsx"
import { useSession } from "../store/session.ts"
import type { GuardEvent } from "../types.ts"

// Only the newest upload may write the session. It outlives the page, so it is not page state.
let latestUpload = 0

export function PassportPage() {
  const passport = useSession((state) => state.passport)
  const events = useSession((state) => state.passportEvents)
  const setPassport = useSession((state) => state.setPassport)
  const clearPassport = useSession((state) => state.clearPassport)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const input = event.currentTarget.elements.namedItem("cv")
    if (!(input instanceof HTMLInputElement) || !input.files?.[0]) {
      setError("Choose a PDF or a .txt file.")
      return
    }
    const upload = ++latestUpload
    setLoading(true)
    setError(null)
    try {
      const response = await postPassport(input.files[0], null)
      if (upload !== latestUpload) return
      setPassport(response.passport, response.guard_events)
    } catch (caught) {
      if (upload !== latestUpload) return
      clearPassport()
      setError(caught instanceof ApiError ? caught.message : "The passport request failed.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold">Passport</h2>
        <p className="text-sm text-muted-foreground">
          Upload a fictional CV. The sample student is Lotte Vermeulen.
        </p>
      </div>
      <form onSubmit={onSubmit} className="flex flex-wrap items-center gap-3">
        <input name="cv" type="file" accept=".pdf,.txt,application/pdf,text/plain" />
        <Button type="submit" disabled={loading}>
          {loading ? "Reading the CV…" : "Build passport"}
        </Button>
      </form>
      {error ? <p className="text-sm text-destructive">{error}</p> : null}
      {passport ? (
        <div className="space-y-3">
          <p className="text-sm text-muted-foreground">Student id: {passport.student_id}</p>
          <h3 className="text-lg font-semibold">Skills</h3>
          {passport.skills.length === 0 ? (
            <p className="text-sm">No skills were kept.</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {passport.skills.map((skill) => (
                <Card key={`${skill.name}-${skill.sources[0]?.locator ?? ""}`}>
                  <CardHeader>
                    <CardTitle>{skill.name}</CardTitle>
                    {skill.level ? (
                      <p className="text-sm text-muted-foreground">{skill.level}</p>
                    ) : null}
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {skill.sources.map((source) => (
                      <blockquote key={source.locator} className="border-l-2 pl-3 text-sm">
                        {source.excerpt ?? "No quote stored."}
                      </blockquote>
                    ))}
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
          <SectionGroup
            title="Education"
            empty={sectionEmpty(events, passport.education.length)}
          >
            {passport.education.map((item) => (
              <Card key={`${item.institution}-${item.degree}-${item.excerpt}`}>
                <CardHeader>
                  <CardTitle>{item.degree}</CardTitle>
                  <p className="text-sm text-muted-foreground">
                    {[item.institution, item.field, dateRange(item.start, item.end)]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                </CardHeader>
                <CardContent>
                  <Quote excerpt={item.excerpt} />
                </CardContent>
              </Card>
            ))}
          </SectionGroup>
          <SectionGroup
            title="Projects"
            empty={sectionEmpty(events, passport.projects.length)}
          >
            {passport.projects.map((item) => (
              <Card key={`${item.title}-${item.excerpt}`}>
                <CardHeader>
                  <CardTitle>{item.title}</CardTitle>
                  {item.description ? (
                    <p className="text-sm text-muted-foreground">{item.description}</p>
                  ) : null}
                </CardHeader>
                <CardContent className="space-y-2">
                  {item.technologies.length > 0 ? (
                    <p className="text-sm">{item.technologies.join(", ")}</p>
                  ) : null}
                  <Quote excerpt={item.excerpt} />
                </CardContent>
              </Card>
            ))}
          </SectionGroup>
          <SectionGroup
            title="Experience"
            empty={sectionEmpty(events, passport.experience.length)}
          >
            {passport.experience.map((item) => (
              <Card key={`${item.organization}-${item.role ?? ""}-${item.excerpt}`}>
                <CardHeader>
                  <CardTitle>{item.organization}</CardTitle>
                  <p className="text-sm text-muted-foreground">
                    {[item.role, dateRange(item.start, item.end)].filter(Boolean).join(" · ")}
                  </p>
                </CardHeader>
                <CardContent className="space-y-2">
                  {item.description ? <p className="text-sm">{item.description}</p> : null}
                  <Quote excerpt={item.excerpt} />
                </CardContent>
              </Card>
            ))}
          </SectionGroup>
        </div>
      ) : null}
    </section>
  )
}

function sectionEmpty(events: GuardEvent[], count: number): string | null {
  if (count > 0) {
    return null
  }
  const unavailable = events.some(
    (event) => event.layer === "evidence" && event.detail === "sections unavailable",
  )
  return unavailable ? "Sections unavailable." : "None were found."
}

function dateRange(start: string | null, end: string | null): string {
  return [start, end].filter(Boolean).join(" – ")
}

function Quote({ excerpt }: { excerpt: string }) {
  return <blockquote className="border-l-2 pl-3 text-sm">{excerpt}</blockquote>
}

function SectionGroup({
  title,
  empty,
  children,
}: {
  title: string
  empty: string | null
  children: ReactNode
}) {
  return (
    <div className="space-y-3">
      <h3 className="text-lg font-semibold">{title}</h3>
      {empty ? (
        <p className="text-sm">{empty}</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">{children}</div>
      )}
    </div>
  )
}
