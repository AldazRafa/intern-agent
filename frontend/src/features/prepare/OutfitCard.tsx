import { useEffect, useState } from "react"
import { Shirt } from "lucide-react"
import { base } from "../../api.ts"
import { Badge } from "@/components/ui/badge.tsx"
import { Button } from "@/components/ui/button.tsx"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group.tsx"

const codes = ["formal", "business casual", "smart casual", "casual"] as const
const fits = [
  { id: "women", label: "Women" },
  { id: "men", label: "Men" },
  { id: "neutral", label: "Neutral" },
] as const

/** Optional AI outfit mood board (#26). Hidden unless the backend runs with OUTFIT_IMAGES=1. */
export function OutfitCard() {
  const [enabled, setEnabled] = useState(false)
  const [code, setCode] = useState<string>("business casual")
  const [style, setStyle] = useState("")
  const [fit, setFit] = useState<(typeof fits)[number]["id"]>("neutral")
  const [state, setState] = useState<{ kind: "idle" | "loading" } | { kind: "done"; url: string } | { kind: "error" }>({ kind: "idle" })

  useEffect(() => {
    fetch(`${base}/outfit/status`)
      .then((response) => response.json() as Promise<{ enabled: boolean }>)
      .then((body) => setEnabled(body.enabled))
      .catch(() => setEnabled(false))
  }, [])

  if (!enabled) return null

  async function generate() {
    setState({ kind: "loading" })
    try {
      const response = await fetch(`${base}/outfit/board`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dress_code: code, style, fit }),
      })
      if (!response.ok) throw new Error()
      setState({ kind: "done", url: URL.createObjectURL(await response.blob()) })
    } catch {
      setState({ kind: "error" })
    }
  }

  return (
    <section className="space-y-3 rounded-xl border bg-card p-4">
      <h3 className="flex flex-wrap items-center gap-2 text-lg font-semibold">
        <Shirt className="size-5" aria-hidden /> Outfit ideas
        <Badge variant="outline">AI-generated</Badge>
      </h3>
      <div className="flex flex-wrap items-end gap-3">
        <label className="space-y-1 text-sm">
          <span className="block font-medium">Dress code</span>
          <select value={code} onChange={(event) => setCode(event.target.value)} className="h-9 rounded-md border bg-background px-2">
            {codes.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <div className="space-y-1 text-sm">
          <span className="block font-medium">Fit</span>
          <ToggleGroup
            type="single"
            variant="outline"
            size="sm"
            spacing={0}
            aria-label="Fit"
            value={fit}
            onValueChange={(value) => {
              if (value === "women" || value === "men" || value === "neutral") setFit(value)
            }}
          >
            {fits.map((item) => (
              <ToggleGroupItem key={item.id} value={item.id}>
                {item.label}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
        </div>
        <label className="space-y-1 text-sm">
          <span className="block font-medium">Your style (optional)</span>
          <input
            value={style}
            maxLength={80}
            placeholder="minimal, dark colours, sneakers"
            onChange={(event) => setStyle(event.target.value)}
            className="h-9 w-64 rounded-md border bg-background px-2"
          />
        </label>
        <Button onClick={() => void generate()} disabled={state.kind === "loading"}>
          {state.kind === "loading" ? "Generating…" : "Make a mood board"}
        </Button>
      </div>
      {state.kind === "error" ? <p className="text-sm text-destructive">The outfit board could not be made.</p> : null}
      {state.kind === "done" ? (
        <figure className="space-y-1">
          <img src={state.url} alt={`AI-generated ${code} outfit ideas, clothes only`} className="w-full max-w-lg rounded-lg border" />
          <figcaption className="text-xs text-muted-foreground">
            AI-generated. Clothes only, no real people or products. Check the company's own dress code.
          </figcaption>
        </figure>
      ) : null}
    </section>
  )
}
