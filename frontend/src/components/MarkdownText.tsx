import Markdown from "react-markdown"
import remarkGfm from "remark-gfm"

/**
 * Render model text as Markdown. Do not add rehype-raw: this text is untrusted,
 * and the default parser leaves raw HTML as text.
 */
export function MarkdownText({ text }: { text: string }) {
  return (
    <div className="prose prose-sm max-w-none dark:prose-invert prose-code:before:content-none prose-code:after:content-none">
      <Markdown remarkPlugins={[remarkGfm]}>{text}</Markdown>
    </div>
  )
}
