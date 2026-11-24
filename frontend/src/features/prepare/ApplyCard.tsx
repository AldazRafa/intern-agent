import { useState } from "react"
import { FileText } from "lucide-react"
import { ApiError, postApplyDraft } from "../../api.ts"
import { Badge } from "@/components/ui/badge.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Skeleton } from "@/components/ui/skeleton.tsx"
import { useGuardLog } from "../../store/guards.ts"
import type { ApplicationDraft, EvidencedLine, RankedPosting, SkillPassport } from "../../types.ts"

/** CV highlights and an application email from evidenced claims only (#18). Nothing is sent; the student downloads it. */
export function ApplyCard({ passport, match }: { passport: SkillPassport; match: RankedPosting }) {
  const [draft, setDraft] = useState<ApplicationDraft["draft"] | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    setLoading(true)
    setError(null)
    try {
      const body = await postApplyDraft(passport, match)
      useGuardLog.getState().log("ask", body.guard_events)
      setDraft(body.draft)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The API is not reachable.")
    } finally {
      setLoading(false)
    }
  }

  function download(markdown: string) {
    const url = URL.createObjectURL(new Blob([markdown], { type: "text/markdown" }))
    const link = document.createElement("a")
    link.href = url
    link.download = `application-${match.id}.md`
    link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <section className="space-y-3 rounded-xl border bg-card p-4">
      <h3 className="flex items-center gap-2 text-lg font-semibold">
        <FileText className="size-5" aria-hidden /> Application draft
      </h3>
      <p className="text-sm text-muted-foreground">
        CV highlights and an email built only from your passport. Every line cites its evidence; a line that names
        something your passport does not show is removed. Nothing is sent. Takes about 40 seconds.
      </p>
      {error ? <p className="text-sm text-destructive">{error}</p> : null}
      {loading ? <Skeleton className="h-24 rounded-lg" /> : null}
      {draft ? (
        <div className="space-y-4 text-sm">
          <div className="space-y-2">
            <h4 className="font-medium">CV highlights</h4>
            {draft.cv_highlights.length === 0 ? <p className="text-muted-foreground">No highlight passed the evidence check.</p> : null}
            <ul className="list-disc space-y-1 pl-5">
              {draft.cv_highlights.map((line) => (
                <Line key={line.text} line={line} as="li" />
              ))}
            </ul>
          </div>
          <div className="space-y-2">
            <h4 className="font-medium">Email: {draft.email_subject}</h4>
            {draft.email_paragraphs.map((line) => (
              <Line key={line.text} line={line} as="p" />
            ))}
          </div>
          {draft.dropped.length > 0 ? (
            <div className="space-y-1 rounded-lg border border-dashed p-3 text-muted-foreground">
              <p className="font-medium">Removed by the evidence check ({draft.dropped.length})</p>
              <ul className="list-disc space-y-1 pl-5">
                {draft.dropped.map((item) => (
                  <li key={item.text}>
                    <span className="line-through">{item.text}</span> ({item.reason})
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant={draft ? "outline" : "default"} onClick={() => void load()} disabled={loading}>
          {loading ? "Writing the draft…" : draft ? "Write again" : "Write the draft"}
        </Button>
        {draft ? (
          <Button type="button" onClick={() => download(draft.markdown)}>
            Approve and download .md
          </Button>
        ) : null}
      </div>
    </section>
  )
}

function Line({ line, as: Tag }: { line: EvidencedLine; as: "li" | "p" }) {
  return (
    <Tag>
      {line.text}{" "}
      {line.chunk_ids.map((id) => (
        <Badge key={id} variant="outline" className="ml-1 font-mono text-xs">
          {id}
        </Badge>
      ))}
    </Tag>
  )
}
