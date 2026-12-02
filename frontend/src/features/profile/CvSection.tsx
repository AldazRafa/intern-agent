import type { ReactNode } from "react"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion.tsx"
import { Quote } from "./SkillChips.tsx"

export interface CvRow {
  key: string
  title: string
  meta: string
  excerpt: string
  body?: ReactNode
}

/** One CV section. Each row opens to show the quote it was copied from. */
export function CvSection({ title, rows, empty }: { title: string; rows: CvRow[]; empty: string }) {
  return (
    <section className="space-y-3">
      <h3 className="text-lg font-semibold tracking-tight">{title}</h3>
      {rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">{empty}</p>
      ) : (
        <Accordion type="multiple" className="rounded-xl border bg-card px-2 shadow-[0_1px_2px_0_rgb(0_0_0/0.04)] dark:shadow-none">
          {rows.map((row) => (
            <AccordionItem key={row.key} value={row.key}>
              <AccordionTrigger>
                <span className="flex flex-col gap-0.5 text-left">
                  <span className="font-medium">{row.title}</span>
                  {row.meta ? <span className="text-sm font-normal text-muted-foreground">{row.meta}</span> : null}
                </span>
              </AccordionTrigger>
              <AccordionContent className="space-y-2">
                {row.body}
                <Quote excerpt={row.excerpt} />
              </AccordionContent>
            </AccordionItem>
          ))}
        </Accordion>
      )}
    </section>
  )
}
