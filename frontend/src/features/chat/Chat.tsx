import { useEffect, useRef, useState, type KeyboardEvent } from "react"
import { ArrowUp, BookOpen, Briefcase, Check, Copy, ShieldAlert, Square, UserRound, Wrench, type LucideIcon } from "lucide-react"
import { Link, useLocation } from "react-router"
import { MarkdownText } from "../../components/MarkdownText.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Textarea } from "@/components/ui/textarea.tsx"
import { useChat } from "../../store/chat.ts"
import { useUi } from "../../store/ui.ts"
import { ask, decide, stopAnswer } from "./ask.ts"
import { AgentTrace } from "./AgentTrace.tsx"
import { findMatch, percent } from "../matches/score.ts"
import { useSession } from "../../store/session.ts"
import {
  citedSources,
  keepKnownCitations,
  layerName,
  suggestionsFor,
  type ChatMessage,
  type ChatSource,
} from "./chat.ts"

/** The conversation and its input. Used in the side panel and on the chat page. */
export function Chat() {
  const thread = useChat((state) => state.threads.find((item) => item.id === state.activeId) ?? null)
  const { pathname } = useLocation()
  const match = useSession((state) => findMatch(state.matches, state.selectedMatchId))
  const suggestions = suggestionsFor(pathname, match ? percent(match.display_score) : null)
  const end = useRef<HTMLDivElement>(null)
  const messages = thread?.messages ?? []
  const last = messages.at(-1)
  const pending = last?.status === "pending"

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" })
  }, [messages.length, last?.status, last?.text])

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto px-4 py-4" aria-live="polite">
        {messages.length === 0 ? (
          <div className="space-y-3 pt-6">
            <p className="text-lg font-semibold">Ask about internships, skills or your studies</p>
            <p className="text-sm text-muted-foreground">
              Answers come from a model on this laptop. It reads the course catalog, your passport and the
              match you picked, and cites what it used.
            </p>
            <Suggestions items={suggestions} />
          </div>
        ) : (
          messages.map((message) =>
            message.role === "user" ? (
              <p key={message.id} className="ml-auto w-fit max-w-[85%] rounded-2xl bg-muted px-4 py-2 whitespace-pre-wrap">
                {message.text}
              </p>
            ) : (
              <Answer key={message.id} message={message} threadId={thread?.id ?? ""} />
            ),
          )
        )}
        {messages.length > 0 && !pending ? <Suggestions items={suggestions} /> : null}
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

function Answer({ message, threadId }: { message: ChatMessage; threadId: string }) {
  const demoMode = useUi((state) => state.health.demoMode)
  if (message.status === "approval" && message.pending) {
    return (
      <div className="space-y-3">
        <div className="space-y-2 rounded-xl border border-brand/40 bg-accent p-4 text-sm">
          <p className="font-medium text-accent-foreground">InternAgent wants to save data for you. Allow it?</p>
          <p>
            <code>{message.pending.tool}</code> with <code>{JSON.stringify(message.pending.args)}</code>
          </p>
          <div className="flex gap-2">
            <Button type="button" size="sm" onClick={() => void decide(threadId, message.id, true)}>
              Approve
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={() => void decide(threadId, message.id, false)}>
              Reject
            </Button>
          </div>
        </div>
        {message.trace?.length ? <AgentTrace events={message.trace} /> : null}
      </div>
    )
  }
  if (message.status === "pending") {
    return (
      <div className="space-y-2">
        {message.text ? <MarkdownText text={keepKnownCitations(message.text, message.sources ?? [])} /> : null}
        <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
          <span className="size-2 animate-pulse rounded-full bg-brand motion-reduce:animate-none" aria-hidden />
          {message.text
            ? "Writing…"
            : (message.sources ?? []).length > 0
              ? "Reading the sources…"
              : "Checking the question…"}
        </p>
      </div>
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
  const cited = citedSources(message)
  return (
    <div className="space-y-3">
      <MarkdownText text={keepKnownCitations(message.text, message.sources ?? [])} />
      {cited.length > 0 ? (
        <div className="space-y-2">
          <p className="text-sm font-medium">
            {cited.length} {cited.length === 1 ? "source" : "sources"}
          </p>
          <ul className="space-y-2">
            {cited.map((source) => (
              <li key={source.id}>
                <SourceCard source={source} />
              </li>
            ))}
          </ul>
        </div>
      ) : message.sources ? (
        <p className="text-sm text-muted-foreground">General advice. No source was cited.</p>
      ) : null}
      {message.trace?.length ? <AgentTrace events={message.trace} /> : null}
      <CopyButton text={message.text} />
    </div>
  )
}

const SOURCE: Record<ChatSource["kind"], { icon: LucideIcon; to: string }> = {
  course: { icon: BookOpen, to: "/courses" },
  passport: { icon: UserRound, to: "/profile" },
  match: { icon: Briefcase, to: "/matches" },
}

function SourceCard({ source }: { source: ChatSource }) {
  const { icon: Icon, to } = SOURCE[source.kind]
  const external = source.href && /^https?:\/\//i.test(source.href) ? source.href : null
  const className =
    "flex gap-3 rounded-lg border bg-card p-3 text-sm outline-none hover:border-brand focus-visible:ring-3 focus-visible:ring-ring/50"
  const body = (
    <>
      <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-accent text-xs font-medium text-accent-foreground">
        {source.n}
      </span>
      <span className="min-w-0 space-y-0.5">
        <span className="flex items-center gap-1 font-medium">
          <Icon className="size-3.5 shrink-0" aria-hidden /> {source.label}
        </span>
        <span className="line-clamp-2 text-muted-foreground">{source.excerpt}</span>
      </span>
    </>
  )
  return external ? (
    <a href={external} target="_blank" rel="noopener noreferrer" className={className}>
      {body}
    </a>
  ) : (
    <Link to={to} className={className}>
      {body}
    </Link>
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
  const agentMode = useUi((state) => state.agentMode)
  const setAgentMode = useUi((state) => state.setAgentMode)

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
      <Button
        type="button"
        size="icon"
        variant={agentMode ? "default" : "outline"}
        aria-pressed={agentMode}
        aria-label={agentMode ? "Agent with tools is on" : "Agent with tools is off"}
        title={agentMode ? "Agent with tools: on (slower, can use MCP tools and save data with your approval)" : "Agent with tools: off"}
        onClick={() => setAgentMode(!agentMode)}
      >
        <Wrench />
      </Button>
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
