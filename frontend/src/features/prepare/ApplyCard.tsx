import { useState } from "react"
import { FileText } from "lucide-react"
import { ApiError, postApplyDraft, streamApplyDraft } from "../../api.ts"
import { Badge } from "@/components/ui/badge.tsx"
import { Button } from "@/components/ui/button.tsx"
import { ThinkingIndicator } from "../chat/ThinkingIndicator.tsx"
import { useGuardLog } from "../../store/guards.ts"
import type { ApplicationDraft, DraftEvidenceLine, EvidencedLine, RankedPosting, SkillPassport } from "../../types.ts"
import { applyDraftEvent, emptyPreview, type DraftPreview } from "./draftStream.ts"

/** CV highlights and an application email from evidenced claims only (#18). Nothing is sent; the student downloads it. */
export function ApplyCard({ passport, match }: { passport: SkillPassport; match: RankedPosting }) {
  const [draft, setDraft] = useState<ApplicationDraft["draft"] | null>(null)
  const [preview, setPreview] = useState<DraftPreview>(emptyPreview())
  const [lines, setLines] = useState<DraftEvidenceLine[] | null>(null)
  const [phase, setPhase] = useState<"idle" | "waiting" | "typing" | "fallback" | "done">("idle")
  const [error, setError] = useState<string | null>(null)

  async function load() {
    setPhase("waiting")
    setError(null)
    setDraft(null)
    setPreview(emptyPreview())
    setLines(null)
    try {
      const streamed = await streamApplyDraft(passport, match, (event) => {
        if (
          event.type === "subject" ||
          event.type === "paragraph_delta" ||
          event.type === "paragraph_done" ||
          event.type === "highlight"
        ) {
          setPhase("typing")
          setPreview((current) => applyDraftEvent(current, event))
        }
        if (event.type === "fallback") {
          setPhase("fallback")
          setPreview(applyDraftEvent(emptyPreview(), event))
        }
        if (event.type === "evidence") {
          useGuardLog.getState().log("ask", event.guard_events ?? [])
          setDraft(event.draft)
          setLines(event.lines)
        }
        if (event.type === "error") setError(event.message)
        if (event.type === "done") setPhase("done")
      })
      if (!streamed) {
        const body = await postApplyDraft(passport, match)
        useGuardLog.getState().log("ask", body.guard_events)
        setDraft(body.draft)
      }
      setPhase("done")
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The API is not reachable.")
      setPhase("idle")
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

  function copyMarkdown(markdown: string) {
    void navigator.clipboard.writeText(markdown)
  }

  const busy = phase === "waiting" || phase === "typing" || phase === "fallback"
  const ready = phase === "done" && draft !== null
  const think = phase === "waiting" || phase === "fallback"

  return (
    <section className="space-y-3 rounded-xl border bg-card p-4">
      <h3 className="flex items-center gap-2 text-lg font-semibold">
        <FileText className="size-5" aria-hidden /> Application draft
      </h3>
      <p className="text-sm text-muted-foreground">
        CV highlights and an email built only from your passport. Every line cites its evidence; a line that names
        something your passport does not show is removed. Nothing is sent.
      </p>
      {error ? <p className="text-sm text-destructive">{error}</p> : null}
      {think ? <ThinkingIndicator active label="Writing the draft…" steps={[]} /> : null}
      {phase === "typing" ? <StreamingDraft preview={preview} /> : null}
      {draft && phase !== "typing" ? <FinishedDraft draft={draft} lines={lines} /> : null}
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant={draft ? "outline" : "default"} onClick={() => void load()} disabled={busy}>
          {busy ? "Writing the draft…" : draft ? "Write again" : "Write the draft"}
        </Button>
        {draft ? (
          <>
            <Button type="button" variant="outline" disabled={!ready} onClick={() => copyMarkdown(draft.markdown)}>
              Copy
            </Button>
            <Button type="button" disabled={!ready} onClick={() => download(draft.markdown)}>
              Approve and download .md
            </Button>
          </>
        ) : null}
      </div>
    </section>
  )
}

function StreamingDraft({ preview }: { preview: DraftPreview }) {
  const openIndex = preview.paragraphs.reduce((found, item, index) => (item.done ? found : index), -1)
  const cursorOnSubject = preview.paragraphs.length === 0
  return (
    <div className="space-y-4 text-sm">
      <div className="space-y-2">
        <h4 className="font-medium">
          Subject: {preview.subject}
          {cursorOnSubject ? <Cursor /> : null}
        </h4>
        {preview.paragraphs.map((line, index) => (
          <p key={index}>
            {line.text}
            {openIndex === index ? <Cursor /> : null}{" "}
            {line.done
              ? (line.chunk_ids ?? []).map((id) => (
                  <Badge key={id} variant="outline" className="ml-1 font-mono text-xs">
                    {id}
                  </Badge>
                ))
              : null}
          </p>
        ))}
      </div>
      {preview.highlights.length > 0 ? (
        <div className="space-y-2">
          <h4 className="font-medium">CV highlights</h4>
          <ul className="list-disc space-y-1 pl-5">
            {preview.highlights.map((line) => (
              <Line key={line.text} line={line} as="li" />
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

function FinishedDraft({
  draft,
  lines,
}: {
  draft: ApplicationDraft["draft"]
  lines: DraftEvidenceLine[] | null
}) {
  return (
    <div className="space-y-4 text-sm">
      {lines ? (
        <p className="text-muted-foreground">
          Evidence check: {lines.filter((item) => item.supported).length} of {lines.length} lines supported.
        </p>
      ) : null}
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

function Cursor() {
  return (
    <span className="draft-cursor" aria-hidden>
      {" "}
    </span>
  )
}
