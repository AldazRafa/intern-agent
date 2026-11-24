import type { GuardEvent, GuardLayer } from "../../types.ts"

export type MessageStatus = "pending" | "done" | "blocked" | "error" | "stopped"

export interface ChatMessage {
  id: string
  role: "user" | "assistant"
  text: string
  status: MessageStatus
  /** The guard layer that blocked this answer, when one did. */
  blockedBy: GuardLayer | null
}

export interface ChatThread {
  id: string
  title: string
  messages: ChatMessage[]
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

/**
 * Starter questions per step. POST /ask does not see the passport or the
 * matches yet, so these are questions it can answer without them.
 */
const SUGGESTIONS: Record<string, string[]> = {
  "/profile": ["What makes a CV strong for a first internship?", "How should I describe a school project on my CV?"],
  "/courses": ["Which skills matter most for a data internship?", "How do I show what I learned in a course?"],
  "/matches": ["Should I do my internship in Brussels?", "How do I compare two internship offers?"],
  "/prepare": ["How do I prepare for a technical interview?", "What should I ask the interviewer?"],
}

export function suggestionsFor(pathname: string): string[] {
  return SUGGESTIONS[pathname] ?? SUGGESTIONS["/profile"]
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
