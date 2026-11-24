import { ApiError, postAsk } from "../../api.ts"
import { useChat } from "../../store/chat.ts"
import { useGuardLog } from "../../store/guards.ts"
import { blockedLayer } from "./chat.ts"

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
  const { threadId, answerId } = chat.addTurn(text)
  const controller = new AbortController()
  running = controller
  try {
    const response = await postAsk(text, null, controller.signal)
    useGuardLog.getState().log("ask", response.guard_events)
    if (response.allowed && response.answer) {
      chat.patchMessage(threadId, answerId, { status: "done", text: response.answer })
    } else {
      chat.patchMessage(threadId, answerId, { status: "blocked", blockedBy: blockedLayer(response.guard_events) })
    }
  } catch (caught) {
    if (controller.signal.aborted) {
      chat.patchMessage(threadId, answerId, { status: "stopped" })
    } else {
      chat.patchMessage(threadId, answerId, {
        status: "error",
        text: caught instanceof ApiError ? caught.message : "The assistant could not be reached.",
      })
    }
  } finally {
    running = null
  }
}
