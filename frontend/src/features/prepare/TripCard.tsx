import { useState, type FormEvent } from "react"
import { TrainFront } from "lucide-react"
import { ApiError, postTrip } from "../../api.ts"
import { Badge } from "@/components/ui/badge.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Input } from "@/components/ui/input.tsx"
import type { TrainLeg, TripPlan } from "../../types.ts"
import { stationFor } from "./plan.ts"

/** Real NMBS/SNCB trains to the interview, through the iRail MCP server (#46). */
export function TripCard({ city }: { city: string }) {
  const [form, setForm] = useState({ from_station: "Kortrijk", to_station: stationFor(city), date: "", interview_time: "10:00" })
  const [state, setState] = useState<{ kind: "idle" | "loading" } | { kind: "done"; trip: TripPlan } | { kind: "error"; text: string }>({ kind: "idle" })

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (form.from_station.trim().toLowerCase() === form.to_station.trim().toLowerCase()) {
      setState({ kind: "error", text: `The interview is in ${form.to_station.trim()}, the same station you leave from. Change "From station" to where you live.` })
      return
    }
    setState({ kind: "loading" })
    try {
      setState({ kind: "done", trip: await postTrip(form) })
    } catch (caught) {
      setState({ kind: "error", text: caught instanceof ApiError ? caught.message : "The API is not reachable." })
    }
  }

  const field = (key: keyof typeof form, label: string, type = "text") => (
    <label className="space-y-1 text-sm">
      <span className="block font-medium">{label}</span>
      <Input type={type} required value={form[key]} onChange={(event) => setForm({ ...form, [key]: event.target.value })} />
    </label>
  )

  return (
    <section className="space-y-3 rounded-xl border bg-card p-4">
      <h3 className="flex flex-wrap items-center gap-2 text-lg font-semibold">
        <TrainFront className="size-5" aria-hidden /> Trip to the interview
        <Badge variant="outline">via iRail MCP</Badge>
      </h3>
      <form onSubmit={(event) => void submit(event)} className="grid gap-3 sm:grid-cols-2">
        {field("from_station", "From station")}
        {field("to_station", "To station")}
        {field("date", "Interview date", "date")}
        {field("interview_time", "Interview time", "time")}
        <Button type="submit" disabled={state.kind === "loading"} className="sm:col-span-2 sm:w-fit">
          {state.kind === "loading" ? "Asking iRail…" : "Plan the trip"}
        </Button>
      </form>
      {state.kind === "error" ? <p className="text-sm text-destructive">{state.text}</p> : null}
      {state.kind === "done" ? (
        <div className="space-y-2 text-sm">
          <p className="text-muted-foreground">Be there by {state.trip.plan.latest_arrival_wanted.slice(11)}. {state.trip.plan.note}</p>
          {state.trip.plan.recommended ? <Leg label="Take" leg={state.trip.plan.recommended} /> : <p>No train arrives early enough on that day.</p>}
          {state.trip.plan.backup ? <Leg label="Backup" leg={state.trip.plan.backup} /> : null}
        </div>
      ) : null}
    </section>
  )
}

function Leg({ label, leg }: { label: string; leg: TrainLeg }) {
  return (
    <p className="rounded-lg border p-3">
      <span className="font-medium">{label}:</span> {leg.train}, {leg.departure.slice(11)} {leg.departure_station} (platform{" "}
      {leg.departure_platform || "?"}) → {leg.arrival.slice(11)} {leg.arrival_station}. {leg.duration_minutes} min,{" "}
      {leg.transfers === 0 ? "direct" : `${leg.transfers} transfer${leg.transfers > 1 ? "s" : ""}`}
      {leg.departure_delay_minutes ? `, ${leg.departure_delay_minutes} min delay now` : ""}.
    </p>
  )
}
