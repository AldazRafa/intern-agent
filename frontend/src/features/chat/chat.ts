import type { GuardEvent, GuardLayer, TraceEvent } from "../../types.ts"

export type MessageStatus = "pending" | "approval" | "done" | "blocked" | "error" | "stopped"

/** One numbered thing an answer may cite, sent by the API before the answer. */
export interface ChatSource {
  n: number
  kind: "course" | "passport" | "match"
  id: string
  label: string
  excerpt: string
  href: string | null
}

export interface ChatMessage {
  id: string
  role: "user" | "assistant"
  text: string
  status: MessageStatus
  /** The guard layer that blocked this answer, when one did. */
  blockedBy: GuardLayer | null
  /** What the answer could cite, and the numbers it did cite. Empty for answers without retrieval. */
  sources?: ChatSource[]
  cited?: number[]
  /** Agent mode: every model call, tool call and guard verdict of this answer. */
  trace?: TraceEvent[]
  /** Agent mode: a tool call waiting for the student's approval. */
  pending?: { tool: string; args: Record<string, unknown> } | null
  /** Honest progress labels from the stream, newest last. */
  steps?: string[]
}

export interface ChatThread {
  id: string
  title: string
  messages: ChatMessage[]
  /** The backend agent's thread id, so a paused turn can be resumed. */
  agentThreadId?: string
}

export const MAX_THREADS = 20
const TITLE_LENGTH = 48

/** A thread is named after its first question. */
export function threadTitle(question: string): string {
  const line = question.trim().replace(/\s+/g, " ")
  return line.length > TITLE_LENGTH ? `${line.slice(0, TITLE_LENGTH - 1)}…` : line
}

export function blockedLayer(events: GuardEvent[]): GuardLayer | null {
  return events.find((event) => event.verdict === "block")?.layer ?? null
}

const LAYER_NAME: Record<GuardLayer, string> = {
  input: "input guard",
  topic: "topic guard",
  retrieval: "retrieval guard",
  ingestion: "ingestion scan",
  tool: "tool guard",
  output: "leak check",
  evidence: "evidence check",
}

export function layerName(layer: GuardLayer): string {
  return LAYER_NAME[layer]
}

const SUGGESTIONS: Record<string, string[]> = {
  "/profile": ["Which of my skills fit a data internship?", "How should I describe a school project on my CV?"],
  "/courses": ["What do we learn in Basic Programming?", "Which first-year courses cover Python?"],
  "/matches": ["Should I do my internship in Brussels?", "Which courses cover SQL?"],
  "/prepare": ["How do I prepare for a technical interview?", "What should I ask the interviewer?"],
}

/** Starter questions per step. A chosen match adds a question about its score. */
export function suggestionsFor(pathname: string, matchPercent: string | null = null): string[] {
  const items = SUGGESTIONS[pathname] ?? SUGGESTIONS["/profile"]
  return matchPercent ? [`Why is this match ${matchPercent}?`, ...items] : items
}

/** Remove `[n]` markers that do not point at a source of this answer. */
export function keepKnownCitations(text: string, sources: ChatSource[]): string {
  const known = new Set(sources.map((source) => source.n))
  return text.replace(/ ?\[(\d{1,2})\]/g, (marker, number: string) => (known.has(Number(number)) ? marker : ""))
}

/** The sources an answer cited, in number order. */
export function citedSources(message: Pick<ChatMessage, "sources" | "cited">): ChatSource[] {
  const cited = new Set(message.cited ?? [])
  return (message.sources ?? []).filter((source) => cited.has(source.n))
}

/** Keep a new progress label. The same label in a row is ignored. */
export function rememberStep(steps: string[], label: string): string[] {
  const text = label.trim()
  if (!text || steps.at(-1) === text) return steps
  return [...steps, text]
}

export interface SseEvent {
  event: string
  data: unknown
}

/** Split a server-sent-events buffer into finished events and the unfinished rest. */
export function parseSse(buffer: string): { events: SseEvent[]; rest: string } {
  const blocks = buffer.split("\n\n")
  const rest = blocks.pop() ?? ""
  const events: SseEvent[] = []
  for (const block of blocks) {
    let event = "message"
    let data = ""
    for (const line of block.split("\n")) {
      if (line.startsWith("event: ")) event = line.slice(7)
      else if (line.startsWith("data: ")) data += line.slice(6)
    }
    if (!data) continue
    try {
      events.push({ event, data: JSON.parse(data) })
    } catch {
      // A broken block is skipped. The stream goes on.
    }
  }
  return { events, rest }
}

/** A reload cannot resume a request, so an answer that was still pending is saved as stopped. */
export function settle(threads: ChatThread[]): ChatThread[] {
  return threads.map((thread) => ({
    ...thread,
    messages: thread.messages.map((message) =>
      message.status === "pending" ? { ...message, status: "stopped" as const } : message,
    ),
  }))
}

/** Put a thread first and keep only the newest ones. */
export function withThread(threads: ChatThread[], thread: ChatThread): ChatThread[] {
  return [thread, ...threads.filter((item) => item.id !== thread.id)].slice(0, MAX_THREADS)
}

export const MAX_HISTORY = 6

/** The last finished messages, sent as context. Blocked, stopped and failed turns are left out. */
export function historyOf(messages: ChatMessage[]): { role: "user" | "assistant"; text: string }[] {
  const answered = new Set<number>()
  messages.forEach((message, index) => {
    if (message.role === "assistant" && message.status === "done") {
      answered.add(index)
      if (messages[index - 1]?.role === "user") answered.add(index - 1)
    }
  })
  return messages
    .filter((_message, index) => answered.has(index))
    .slice(-MAX_HISTORY)
    .map((message) => ({ role: message.role, text: message.text }))
}
