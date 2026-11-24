export type StepId = "profile" | "courses" | "matches" | "prepare"

export interface NavItem {
  id: StepId | "preferences" | "applications" | "admin" | "metrics"
  label: string
  path: string
}

/** The guided flow, in order. */
export const STEPS: NavItem[] = [
  { id: "profile", label: "Profile", path: "/profile" },
  { id: "courses", label: "Courses", path: "/courses" },
  { id: "matches", label: "Matches", path: "/matches" },
  { id: "prepare", label: "Prepare", path: "/prepare" },
]

export const PREFERENCES: NavItem = { id: "preferences", label: "Preferences", path: "/onboarding" }
export const APPLICATIONS: NavItem = { id: "applications", label: "Applications", path: "/applications" }
export const ADMIN: NavItem = { id: "admin", label: "Admin", path: "/admin" }
export const METRICS: NavItem = { id: "metrics", label: "Metrics", path: "/metrics" }

/** Sidebar entries. Metrics and the guardrail demo are listed only when the API says DEMO_MODE is on. */
export function navItems(demoMode: boolean): NavItem[] {
  return demoMode ? [...STEPS, APPLICATIONS, PREFERENCES, METRICS, ADMIN] : [...STEPS, APPLICATIONS, PREFERENCES]
}

/** A step is done when its data exists. */
export function stepDone(
  id: StepId,
  session: { hasPassport: boolean; hasYear: boolean; matchCount: number; hasChosenMatch: boolean },
): boolean {
  if (id === "profile") return session.hasPassport
  if (id === "courses") return session.hasYear
  if (id === "matches") return session.matchCount > 0
  return session.hasChosenMatch
}
