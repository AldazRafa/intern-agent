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
import { CITIES, TOP_K } from "./score.ts"

const ALL = "all"

export function MatchFilterBar({ onRank, loading, label }: { onRank: () => void; loading: boolean; label: string }) {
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
          {CITIES.map((city) => (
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
      <Button type="button" onClick={onRank} disabled={loading} className="ml-auto">
        {loading ? "Ranking…" : label}
      </Button>
    </div>
  )
}
