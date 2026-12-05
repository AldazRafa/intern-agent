import type { DraftStreamEvent, EvidencedLine } from "../../types.ts"

export interface PreviewParagraph {
  text: string
  chunk_ids: string[] | null
  done: boolean
}

export interface DraftPreview {
  subject: string
  paragraphs: PreviewParagraph[]
  highlights: EvidencedLine[]
  fallback: boolean
}

export function emptyPreview(): DraftPreview {
  return { subject: "", paragraphs: [], highlights: [], fallback: false }
}

export function applyDraftEvent(preview: DraftPreview, event: DraftStreamEvent): DraftPreview {
  if (event.type === "fallback") return { ...emptyPreview(), fallback: true }
  if (preview.fallback) return preview
  if (event.type === "subject") return { ...preview, subject: event.text }
  if (event.type === "paragraph_delta") {
    const paragraphs = preview.paragraphs.slice()
    while (paragraphs.length <= event.index) {
      paragraphs.push({ text: "", chunk_ids: null, done: false })
    }
    paragraphs[event.index] = { ...paragraphs[event.index], text: event.text }
    return { ...preview, paragraphs }
  }
  if (event.type === "paragraph_done") {
    const paragraphs = preview.paragraphs.slice()
    while (paragraphs.length <= event.index) {
      paragraphs.push({ text: "", chunk_ids: null, done: false })
    }
    paragraphs[event.index] = { ...paragraphs[event.index], chunk_ids: event.chunk_ids, done: true }
    return { ...preview, paragraphs }
  }
  if (event.type === "highlight") {
    return {
      ...preview,
      highlights: [...preview.highlights, { text: event.text, chunk_ids: event.chunk_ids }],
    }
  }
  return preview
}

export function previewHasRawJson(preview: DraftPreview): boolean {
  const parts = [
    preview.subject,
    ...preview.paragraphs.map((item) => item.text),
    ...preview.highlights.map((item) => item.text),
  ]
  return parts.some(
    (text) =>
      text.includes("{") ||
      text.includes("}") ||
      text.includes("email_subject") ||
      text.includes("email_paragraphs") ||
      text.includes("chunk_ids") ||
      text.includes("cv_highlights"),
  )
}
