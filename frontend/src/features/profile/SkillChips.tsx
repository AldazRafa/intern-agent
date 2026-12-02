import { useState } from "react"
import { cn } from "cn"
import { Badge } from "@/components/ui/badge.tsx"
import type { EvidenceSource, SkillEvidence } from "../../types.ts"
import { groupByCategory } from "./skillCategories.ts"

const KIND_LABEL: Record<EvidenceSource["kind"], string> = {
  cv: "CV",
  linkedin_pdf: "LinkedIn PDF",
  linkedin_export: "LinkedIn export",
  github: "GitHub",
  leho: "LEHO",
  project: "Project",
}

/** Skill chips per category. One chip can be open at a time and shows where the skill was read. */
export function SkillChips({ skills }: { skills: SkillEvidence[] }) {
  const [open, setOpen] = useState<string | null>(null)
  const unstated = skills.length > 0 && skills.every((skill) => skill.level == null)
  return (
    <div className="space-y-5">
      {unstated ? <p className="text-xs text-muted-foreground">Level not stated</p> : null}
      {groupByCategory(skills).map((group) => {
        const selected = group.skills.find((skill) => skill.name === open)
        return (
          <div key={group.id} className="space-y-2">
            <h4 className="text-sm font-medium text-muted-foreground">{group.label}</h4>
            <ul className="flex flex-wrap gap-2">
              {group.skills.map((skill) => {
                const isOpen = skill.name === open
                return (
                  <li key={skill.name}>
                    <button
                      type="button"
                      aria-expanded={isOpen}
                      onClick={() => setOpen(isOpen ? null : skill.name)}
                      className={cn(
                        "flex items-center gap-2 rounded-full border bg-card px-3 py-1 text-sm font-medium outline-none hover:border-brand focus-visible:ring-3 focus-visible:ring-ring/50",
                        isOpen && "border-brand bg-accent text-accent-foreground",
                      )}
                    >
                      {skill.name}
                      {skill.sources.length >= 2 ? (
                        <span className="text-xs font-normal text-muted-foreground">
                          {skill.sources.length} sources
                        </span>
                      ) : null}
                    </button>
                  </li>
                )
              })}
            </ul>
            {selected ? <EvidenceCard skill={selected} /> : null}
          </div>
        )
      })}
    </div>
  )
}

function EvidenceCard({ skill }: { skill: SkillEvidence }) {
  return (
    <div className="space-y-3 rounded-xl border bg-card p-4">
      <p className="text-sm font-medium">Where “{skill.name}” was read</p>
      <ul className="space-y-3">
        {skill.sources.map((source) => (
          <li key={`${source.kind}-${source.locator}`} className="space-y-1">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <Badge variant="secondary">{KIND_LABEL[source.kind]}</Badge>
              <span>{source.label}</span>
              <code className="text-xs text-muted-foreground">{source.locator}</code>
            </div>
            <Quote excerpt={source.excerpt ?? "No quote stored."} />
          </li>
        ))}
      </ul>
    </div>
  )
}

export function Quote({ excerpt }: { excerpt: string }) {
  return <blockquote className="border-l-2 border-brand pl-3 text-sm">{excerpt}</blockquote>
}
