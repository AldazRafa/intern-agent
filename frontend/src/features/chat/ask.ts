import { ApiError, postAsk, streamChat } from "../../api.ts"
import { useChat } from "../../store/chat.ts"
import { useGuardLog } from "../../store/guards.ts"
import { useSession } from "../../store/session.ts"
import type { GuardEvent, GuardLayer } from "../../types.ts"
import { findMatch } from "../matches/score.ts"
import { blockedLayer, historyOf, type ChatMessage, type ChatSource, type SseEvent } from "./chat.ts"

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
  let answer = ""
  let finished = false
  const onEvent = ({ event, data }: SseEvent) => {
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
