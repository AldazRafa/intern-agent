import { useState, type FormEvent } from "react"
import { ApiError, postPassport } from "../api.ts"
import { Button } from "@/components/ui/button.tsx"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card.tsx"
import type { SkillPassport } from "../types.ts"

export function PassportPage() {
  const [passport, setPassport] = useState<SkillPassport | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const input = event.currentTarget.elements.namedItem("cv")
    if (!(input instanceof HTMLInputElement) || !input.files?.[0]) {
      setError("Choose a PDF or a .txt file.")
      return
    }
    setLoading(true)
    setError(null)
    try {
      const response = await postPassport(input.files[0], null)
      setPassport(response.passport)
    } catch (caught) {
      setPassport(null)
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
      {error ? <p className="text-sm text-red-700">{error}</p> : null}
      {passport ? (
        <div className="space-y-3">
          <p className="text-sm text-muted-foreground">Student id: {passport.student_id}</p>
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
        </div>
      ) : null}
    </section>
  )
}
