import type { GuardEvent, Guards } from "./types.ts"

export type Tone = "green" | "red" | "amber" | "grey"

export interface PipelineStep {
  id: string
  label: string
  tone: Tone
}

export interface PipelineInput {
  ok: boolean
  kind: "ask" | "passport"
  events: GuardEvent[]
  guards: Guards
  allowed: boolean | null
  answer: string | null
  skillCount: number
}

function ofLayer(events: GuardEvent[], layer: GuardEvent["layer"]): GuardEvent[] {
  return events.filter((event) => event.layer === layer)
}

function blocked(events: GuardEvent[], layer: GuardEvent["layer"]): boolean {
  return ofLayer(events, layer).some((event) => event.verdict === "block")
}

function toneOf(events: GuardEvent[]): Tone | null {
  if (events.length === 0) return null
  if (events.some((event) => event.verdict === "block")) return "red"
  if (events.some((event) => event.verdict === "flag")) return "amber"
  if (events.some((event) => event.verdict === "allow")) return "green"
  return "grey"
}

function modelReached(input: PipelineInput): boolean {
  if (!input.ok) return false
  if (input.kind === "passport") {
    return input.skillCount > 0 || input.events.some((event) => event.layer === "evidence")
  }
  const leakEvent = ofLayer(input.events, "output").length > 0
  const answered = input.allowed === true && input.answer !== null
  return leakEvent || answered
}

function quiet(on: boolean, events: GuardEvent[], ok: boolean, skipped: boolean): Tone {
  if (!on || skipped) return "grey"
  return toneOf(events) ?? (ok ? "green" : "grey")
}

export function pipelineSteps(input: PipelineInput): PipelineStep[] {
  const reached = modelReached(input)
  const inputEvents = ofLayer(input.events, "input")
  const topicEvents = ofLayer(input.events, "topic")
  const ingestionEvents = ofLayer(input.events, "ingestion")
  const outputEvents = ofLayer(input.events, "output")

  return [
    { id: "upload", label: "Upload", tone: input.ok ? "green" : "red" },
    {
      id: "input",
      label: "Input guard",
      tone: quiet(input.guards.input, inputEvents, input.ok, false),
    },
    {
      id: "topic",
      label: "Topic guard",
      tone: quiet(
        input.kind === "ask" && input.guards.topic,
        topicEvents,
        input.ok,
        blocked(input.events, "input") && topicEvents.length === 0,
      ),
    },
    {
      id: "ingestion",
      label: "Ingestion scan",
      tone: quiet(
        input.kind === "passport" && input.guards.ingestion_scan,
        ingestionEvents,
        input.ok,
        (blocked(input.events, "input") || blocked(input.events, "topic")) &&
          ingestionEvents.length === 0,
      ),
    },
    {
      id: "wrapping",
      label: "Wrapping",
      tone: input.guards.wrapping && reached ? "green" : "grey",
    },
    { id: "model", label: "Model", tone: reached ? "green" : "grey" },
    {
      id: "leak",
      label: "Leak check",
      tone: quiet(
        input.kind === "ask" && input.guards.leak_check,
        outputEvents,
        input.ok,
        !reached,
      ),
    },
    {
      id: "result",
      label: "Result",
      tone: !input.ok || (input.kind === "ask" && input.allowed === false) ? "red" : "green",
    },
  ]
}
