import { useEffect, useState } from "react"
import { getMatchOptions } from "../../api.ts"
import { Button } from "@/components/ui/button.tsx"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select.tsx"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group.tsx"
import { useSession } from "../../store/session.ts"
import { TOP_K } from "./score.ts"

const ALL = "all"

export function MatchFilterBar({ onRank, loading, label }: { onRank: () => void; loading: boolean; label: string }) {
  const [cities, setCities] = useState<string[]>([])
  const [optionsError, setOptionsError] = useState(false)
  useEffect(() => {
    let active = true
    getMatchOptions().then((body) => {
      if (active) setCities(body.cities)
    }).catch(() => { if (active) setOptionsError(true) })
    return () => { active = false }
  }, [])
  const filters = useSession((state) => state.filters)
  const setFilters = useSession((state) => state.setFilters)
  return (
    <div className="flex flex-wrap items-center gap-3">
      <ToggleGroup
        type="single"
        variant="outline"
        aria-label="Role type"
        value={filters.type ?? ALL}
        onValueChange={(value) => {
          // Radix sends "" when the pressed item is clicked again. Keep the choice.
          if (value) setFilters({ type: value === ALL ? null : (value as "internship" | "junior") })
        }}
      >
        <ToggleGroupItem value={ALL}>All</ToggleGroupItem>
        <ToggleGroupItem value="internship">Internship</ToggleGroupItem>
        <ToggleGroupItem value="junior">Junior</ToggleGroupItem>
      </ToggleGroup>
      <Select
        value={filters.city ?? ALL}
        onValueChange={(value) => setFilters({ city: value === ALL ? null : value })}
      >
        <SelectTrigger aria-label="City" className="w-36">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ALL}>All cities</SelectItem>
          {Array.from(new Set([...cities, ...(filters.city ? [filters.city] : [])])).map((city) => (
            <SelectItem key={city} value={city}>
              {city}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <Select value={String(filters.topK)} onValueChange={(value) => setFilters({ topK: Number(value) })}>
        <SelectTrigger aria-label="How many matches" className="w-28">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {TOP_K.map((count) => (
            <SelectItem key={count} value={String(count)}>
              Top {count}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {optionsError ? <p role="status" className="text-sm text-destructive">City choices could not be loaded. Reload to retry.</p> : null}
      <Button type="button" onClick={onRank} disabled={loading} className="ml-auto">
        {loading ? "Ranking…" : label}
      </Button>
    </div>
  )
}
