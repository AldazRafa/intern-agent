import { useEffect, useRef, useState, type KeyboardEvent } from "react"
import { ArrowUp, Check, Copy, ShieldAlert, Square } from "lucide-react"
import { Link, useLocation } from "react-router"
import { MarkdownText } from "../../components/MarkdownText.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Textarea } from "@/components/ui/textarea.tsx"
import { useChat } from "../../store/chat.ts"
import { useUi } from "../../store/ui.ts"
import { ask, stopAnswer } from "./ask.ts"
import { layerName, suggestionsFor, type ChatMessage } from "./chat.ts"

/** The conversation and its input. Used in the side panel and on the chat page. */
export function Chat() {
  const thread = useChat((state) => state.threads.find((item) => item.id === state.activeId) ?? null)
  const { pathname } = useLocation()
  const end = useRef<HTMLDivElement>(null)
  const messages = thread?.messages ?? []
  const last = messages.at(-1)
  const pending = last?.status === "pending"

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" })
  }, [messages.length, last?.status])

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto px-4 py-4" aria-live="polite">
        {messages.length === 0 ? (
          <div className="space-y-3 pt-6">
            <p className="text-lg font-semibold">Ask about internships, skills or your studies</p>
            <p className="text-sm text-muted-foreground">
              Answers come from a model on this laptop. It does not read your passport or matches yet.
            </p>
            <Suggestions items={suggestionsFor(pathname)} />
          </div>
        ) : (
          messages.map((message) =>
            message.role === "user" ? (
              <p key={message.id} className="ml-auto w-fit max-w-[85%] rounded-2xl bg-muted px-4 py-2 whitespace-pre-wrap">
                {message.text}
              </p>
            ) : (
              <Answer key={message.id} message={message} />
            ),
          )
        )}
        {messages.length > 0 && !pending ? <Suggestions items={suggestionsFor(pathname)} /> : null}
        <div ref={end} />
      </div>
      <Composer pending={pending} />
    </div>
  )
}

function Suggestions({ items }: { items: string[] }) {
  return (
    <ul className="space-y-2">
      {items.map((item) => (
        <li key={item}>
          <button
            type="button"
            onClick={() => void ask(item)}
            className="w-full rounded-lg border bg-card px-3 py-2 text-left text-sm outline-none hover:border-brand focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {item}
          </button>
        </li>
      ))}
    </ul>
  )
}

function Answer({ message }: { message: ChatMessage }) {
  const demoMode = useUi((state) => state.health.demoMode)
  if (message.status === "pending") {
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
        <span className="size-2 animate-pulse rounded-full bg-brand motion-reduce:animate-none" aria-hidden />
        Checking the question, then answering locally…
      </p>
    )
  }
  if (message.status === "blocked") {
    return (
      <div className="flex gap-3 rounded-xl border border-flag/40 bg-flag-bg p-4 text-flag">
        <ShieldAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
        <div className="space-y-1 text-sm">
          <p className="font-medium">I can't help with that one.</p>
          <p>InternAgent only answers questions about your studies, skills and internships. Try asking it another way.</p>
          {demoMode && message.blockedBy ? (
            <p>
              Blocked by: {layerName(message.blockedBy)}.{" "}
              <Link to="/admin" className="underline">
                See it in Admin
              </Link>
            </p>
          ) : null}
        </div>
      </div>
    )
  }
  if (message.status === "stopped") {
    return <p className="text-sm text-muted-foreground">Stopped before an answer arrived.</p>
  }
  if (message.status === "error") {
    return <p className="text-sm text-destructive">The answer failed. {message.text}</p>
  }
  return (
    <div className="space-y-2">
      <MarkdownText text={message.text} />
      <CopyButton text={message.text} />
    </div>
  )
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      onClick={() => {
        void navigator.clipboard.writeText(text).then(() => {
          setCopied(true)
          setTimeout(() => setCopied(false), 1500)
        })
      }}
    >
      {copied ? <Check /> : <Copy />}
      {copied ? "Copied" : "Copy"}
    </Button>
  )
}

function Composer({ pending }: { pending: boolean }) {
  const [text, setText] = useState("")
  const offline = useUi((state) => state.health.status === "offline")

  function send() {
    if (pending || !text.trim()) return
    void ask(text)
    setText("")
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      send()
    }
  }

  return (
    <form
      className="flex items-end gap-2 border-t p-3"
      onSubmit={(event) => {
        event.preventDefault()
        send()
      }}
    >
      <Textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={onKeyDown}
        rows={1}
        disabled={offline}
        aria-label="Ask a question"
        placeholder={offline ? "The local API is offline" : "Ask a follow-up"}
        className="max-h-40 min-h-10 resize-none"
      />
      {pending ? (
        <Button type="button" size="icon" variant="outline" aria-label="Stop" title="Stop" onClick={stopAnswer}>
          <Square />
        </Button>
      ) : (
        <Button type="submit" size="icon" aria-label="Send" title="Send" disabled={offline || !text.trim()}>
          <ArrowUp />
        </Button>
      )}
    </form>
  )
}
