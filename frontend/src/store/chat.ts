import { create } from "zustand"
import { persist } from "zustand/middleware"
import { settle, threadTitle, withThread, type ChatMessage, type ChatThread } from "../features/chat/chat.ts"

interface ChatState {
  threads: ChatThread[]
  activeId: string | null
  newThread: () => void
  openThread: (id: string) => void
  /** Add a question and an empty pending answer. Returns where the answer goes. */
  addTurn: (question: string) => { threadId: string; answerId: string }
  patchMessage: (threadId: string, id: string, patch: Partial<ChatMessage>) => void
  setAgentThread: (threadId: string, agentThreadId: string) => void
}

/** Chat history. Kept apart from the session, so a new session keeps old conversations. */
export const useChat = create<ChatState>()(
  persist(
    (set, get) => ({
      threads: [],
      activeId: null,
      newThread: () => set({ activeId: null }),
      openThread: (id) => set({ activeId: id }),
      addTurn: (question) => {
        const { threads, activeId } = get()
        const current = threads.find((thread) => thread.id === activeId)
        const thread: ChatThread = current ?? { id: crypto.randomUUID(), title: threadTitle(question), messages: [] }
        const answerId = crypto.randomUUID()
        const messages: ChatMessage[] = [
          ...thread.messages,
          { id: crypto.randomUUID(), role: "user", text: question, status: "done", blockedBy: null },
          { id: answerId, role: "assistant", text: "", status: "pending", blockedBy: null },
        ]
        set({ threads: withThread(threads, { ...thread, messages }), activeId: thread.id })
        return { threadId: thread.id, answerId }
      },
      setAgentThread: (threadId, agentThreadId) =>
        set((state) => ({
          threads: state.threads.map((thread) => (thread.id === threadId ? { ...thread, agentThreadId } : thread)),
        })),
      patchMessage: (threadId, id, patch) =>
        set((state) => ({
          threads: state.threads.map((thread) =>
            thread.id === threadId
              ? {
                  ...thread,
                  messages: thread.messages.map((message) => (message.id === id ? { ...message, ...patch } : message)),
                }
              : thread,
          ),
        })),
    }),
    {
      name: "internagent-chat",
      version: 1,
      partialize: (state) => ({ threads: settle(state.threads), activeId: state.activeId }),
    },
  ),
)
