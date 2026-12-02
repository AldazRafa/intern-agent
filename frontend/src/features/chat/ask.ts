import { ApiError, postAgentResume, postAgentTurn, postAsk, streamChat } from "../../api.ts"
import { useChat } from "../../store/chat.ts"
import { useGuardLog } from "../../store/guards.ts"
import { useSession } from "../../store/session.ts"
import { useUi } from "../../store/ui.ts"
import type { AgentTurn, GuardEvent, GuardLayer } from "../../types.ts"
import { findMatch } from "../matches/score.ts"
import { blockedLayer, historyOf, rememberStep, type ChatMessage, type ChatSource, type SseEvent } from "./chat.ts"

// One question runs at a time. Stop aborts it.
let running: AbortController | null = null

export function stopAnswer(): void {
  running?.abort()
}

/** Ask one question and write the answer, a block, or an error into the thread. */
export async function ask(question: string): Promise<void> {
  const text = question.trim()
  if (!text || running) return
  const chat = useChat.getState()
  const earlier = chat.threads.find((thread) => thread.id === chat.activeId)?.messages ?? []
  const history = historyOf(earlier)
  const { threadId, answerId } = chat.addTurn(text)
  const patch = (change: Partial<ChatMessage>) => chat.patchMessage(threadId, answerId, change)
  const controller = new AbortController()
  running = controller
  try {
    if (useUi.getState().agentMode) {
      const agentThread = chat.threads.find((thread) => thread.id === threadId)?.agentThreadId ?? null
      const turn = await postAgentTurn(text, agentThread, controller.signal)
      useChat.getState().setAgentThread(threadId, turn.thread_id)
      patch(fromAgent(turn))
      return
    }
    const streamed = await grounded(text, history, controller.signal, patch)
    if (!streamed) await plain(text, controller.signal, patch)
  } catch (caught) {
    if (controller.signal.aborted) {
      patch({ status: "stopped" })
    } else {
      patch({ status: "error", text: caught instanceof ApiError ? caught.message : "The assistant could not be reached." })
    }
  } finally {
    running = null
  }
}

/** The streaming, cited answer. Returns false when the API does not have it. */
async function grounded(
  question: string,
  history: ReturnType<typeof historyOf>,
  signal: AbortSignal,
  patch: (change: Partial<ChatMessage>) => void,
): Promise<boolean> {
  const session = useSession.getState()
  const sources: ChatSource[] = []
  const guards: GuardEvent[] = []
  let steps: string[] = []
  let answer = ""
  let finished = false
  const onEvent = ({ event, data }: SseEvent) => {
    if (event === "status") {
      const label = (data as { label?: string }).label ?? ""
      const next = rememberStep(steps, label)
      if (next !== steps) {
        steps = next
        patch({ steps })
      }
    }
    if (event === "guard") guards.push(data as GuardEvent)
    if (event === "source") {
      sources.push(data as ChatSource)
      patch({ sources: [...sources] })
    }
    if (event === "token") {
      answer += (data as { text: string }).text
      patch({ text: answer })
    }
    if (event === "replace") {
      // The output guard removed a sentence that the passport does not back.
      answer = (data as { text: string }).text
      patch({ text: answer })
    }
    if (event === "blocked") {
      finished = true
      patch({ status: "blocked", text: "", sources: [], blockedBy: (data as { layer: GuardLayer }).layer })
    }
    if (event === "error") {
      finished = true
      patch({ status: "error", text: (data as { detail: string }).detail })
    }
    if (event === "done") {
      finished = true
      patch({ status: "done", cited: (data as { cited: number[] }).cited })
    }
  }
  try {
    const supported = await streamChat(
      { question, history, passport: session.passport, match: findMatch(session.matches, session.selectedMatchId) },
      signal,
      onEvent,
    )
    if (!supported) return false
  } finally {
    useGuardLog.getState().log("ask", guards)
  }
  if (!finished) patch({ status: "error", text: "The answer stopped before it was finished." })
  return true
}

/** The older one-shot answer from POST /ask, with no sources. */
async function plain(question: string, signal: AbortSignal, patch: (change: Partial<ChatMessage>) => void) {
  const response = await postAsk(question, null, signal)
  useGuardLog.getState().log("ask", response.guard_events)
  if (response.allowed && response.answer) {
    patch({ status: "done", text: response.answer })
  } else {
    patch({ status: "blocked", blockedBy: blockedLayer(response.guard_events) })
  }
}

/** An agent turn as a chat message: an answer, or a tool call waiting for approval. */
export function fromAgent(turn: AgentTurn, earlier: ChatMessage["trace"] = []): Partial<ChatMessage> {
  const trace = [...(earlier ?? []), ...turn.trace]
  useGuardLog.getState().log(
    "ask",
    turn.trace
      .filter((event) => event.kind === "guard" && /^(allow|block|flag):/.test(event.detail))
      .map((event) => ({
        layer: (["input", "topic", "tool", "output"].includes(event.name) ? event.name : "tool") as GuardLayer,
        verdict: event.detail.split(":")[0] as GuardEvent["verdict"],
        detail: event.detail.slice(event.detail.indexOf(":") + 1).trim(),
      })),
  )
  if (turn.pending) return { status: "approval", pending: turn.pending, trace, text: "" }
  return { status: "done", pending: null, trace, text: turn.answer ?? "" }
}

/** Send the student's decision on a paused tool call and show what the agent did next. */
export async function decide(threadId: string, messageId: string, approve: boolean): Promise<void> {
  const chat = useChat.getState()
  const thread = chat.threads.find((item) => item.id === threadId)
  const message = thread?.messages.find((item) => item.id === messageId)
  if (!thread?.agentThreadId || !message) return
  chat.patchMessage(threadId, messageId, { status: "pending", pending: null })
  try {
    const turn = await postAgentResume(thread.agentThreadId, approve)
    chat.patchMessage(threadId, messageId, fromAgent(turn, message.trace))
  } catch (caught) {
    chat.patchMessage(threadId, messageId, {
      status: "error",
      text: caught instanceof ApiError ? caught.message : "The agent could not be reached.",
    })
  }
}
