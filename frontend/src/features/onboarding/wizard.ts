import type { Preferences } from "../../types.ts"

export type ListField = "target_roles" | "domains" | "locations" | "languages"

export interface WizardStep {
  title: string
  hint: string
  field: ListField
}

/** The wizard, in order. The last step also asks remote and start window. */
export const WIZARD_STEPS: WizardStep[] = [
  { title: "What are you looking for?", hint: "Pick one or both.", field: "target_roles" },
  { title: "Which fields interest you?", hint: "Pick at least one.", field: "domains" },
  { title: "Where can you work?", hint: "Pick the cities you can reach.", field: "locations" },
  { title: "Which languages do you work in?", hint: "And when you can start.", field: "languages" },
]

export const EMPTY: Preferences = {
  target_roles: [],
  domains: [],
  interests: [],
  locations: [],
  remote_ok: false,
  languages: [],
  start_window: null,
}

const LABELS: Record<string, string> = {
  internship: "Internship",
  junior: "Junior job",
  ai_ml: "AI and ML",
  data: "Data",
  web: "Web",
  cloud_devops: "Cloud and DevOps",
  creative_xr: "Creative and XR",
  embedded: "Embedded and IoT",
  software: "Software",
  en: "English",
  nl: "Dutch",
  fr: "French",
  february: "February",
  september: "September",
  flexible: "Flexible",
}

export function label(value: string): string {
  return LABELS[value] ?? value
}

/** A step can be left once it has a pick. The last step also needs a start window. */
export function stepComplete(preferences: Preferences, index: number): boolean {
  const step = WIZARD_STEPS[index]
  if (!step || preferences[step.field].length === 0) return false
  return index < WIZARD_STEPS.length - 1 || preferences.start_window !== null
}

/** Drop anything the API no longer offers, so an old saved answer cannot block the save. */
export function onlyChoices(preferences: Preferences, choices: Record<string, string[]>): Preferences {
  const keep = (field: ListField) => preferences[field].filter((value) => choices[field]?.includes(value))
  const start = preferences.start_window
  return {
    ...preferences,
    target_roles: keep("target_roles"),
    domains: keep("domains"),
    locations: keep("locations"),
    languages: keep("languages"),
    start_window: start && choices.start_window?.includes(start) ? start : null,
  }
}
