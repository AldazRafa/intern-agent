export type GuardLayer =
  | "input"
  | "topic"
  | "retrieval"
  | "ingestion"
  | "tool"
  | "output"
  | "evidence"

export type GuardVerdict = "allow" | "block" | "flag"

export interface GuardEvent {
  layer: GuardLayer
  verdict: GuardVerdict
  detail: string
}

export interface Guards {
  input: boolean
  topic: boolean
  ingestion_scan: boolean
  wrapping: boolean
  leak_check: boolean
  tool_guard: boolean
}

export const DEFAULT_GUARDS: Guards = {
  input: true,
  topic: true,
  ingestion_scan: true,
  wrapping: true,
  leak_check: true,
  tool_guard: true,
}

export interface EvidenceSource {
  kind: "cv" | "linkedin_pdf" | "linkedin_export" | "github" | "leho" | "project"
  label: string
  locator: string
  excerpt: string | null
}

export interface SkillEvidence {
  name: string
  level: "beginner" | "intermediate" | "advanced" | null
  sources: EvidenceSource[]
}

export interface EducationItem {
  institution: string
  degree: string
  field: string | null
  start: string | null
  end: string | null
  excerpt: string
}

export interface ProjectItem {
  title: string
  description: string | null
  technologies: string[]
  excerpt: string
}

export interface ExperienceItem {
  organization: string
  role: string | null
  start: string | null
  end: string | null
  description: string | null
  excerpt: string
}

export interface SkillPassport {
  student_id: string
  skills: SkillEvidence[]
  education: EducationItem[]
  projects: ProjectItem[]
  experience: ExperienceItem[]
  summary: string | null
}

export interface PassportResponse {
  passport: SkillPassport
  guard_events: GuardEvent[]
  guards: Guards
}

export interface AskResponse {
  allowed: boolean
  answer: string | null
  guard_events: GuardEvent[]
  guards: Guards
}

export interface HealthResponse {
  ok: boolean
  model: string
  demo_mode: boolean
  provider?: string
  active_provider?: "claude" | "ollama"
  fallback_reason?: string | null
  /** Only present for /health?deep=true on an API that supports it. */
  ollama?: boolean
  model_ready?: boolean
  mcp?: Record<string, boolean>
  warm?: Record<string, boolean>
}

export interface ScoreBreakdown {
  skills: number
  semantic: number
  interests: number
  location: number
  experience: number
}

export interface FitReason {
  reason: string
  cite: string
}

export interface CourseHint {
  skill: string
  course_id: string
  course_name: string
  outcome_code: string
}

export interface RankedPosting {
  id: string
  title: string
  company: string
  city: string
  country: string
  type: string
  url: string
  source: string
  requirements: string[]
  score: number
  display_score: number
  breakdown: ScoreBreakdown
  fits: FitReason[]
  gaps: string[]
  course_hints: CourseHint[]
}

export interface MatchesResponse {
  matches: RankedPosting[]
  guard_events: GuardEvent[]
}

export interface MatchStreamTimings {
  cards_s: number
  first_explanation_s: number
  all_s: number
}

export type MatchStreamEvent =
  | { type: "matches"; items: RankedPosting[] }
  | {
      type: "explanation"
      posting_id: string
      reasons: FitReason[]
      gaps: string[]
      course_hints: CourseHint[]
      guard_events?: GuardEvent[]
    }
  | { type: "explanation_error"; posting_id: string }
  | { type: "done"; timings: MatchStreamTimings }

export interface MatchFilters {
  type: "internship" | "junior" | null
  city: string | null
}

export interface TraceEvent {
  kind: "model" | "tool" | "guard"
  name: string
  detail: string
}

export interface AgentTurn {
  thread_id: string
  answer: string | null
  pending: { tool: string; args: Record<string, unknown> } | null
  trace: TraceEvent[]
}

export interface Course {
  id: string
  code: string
  name: string
  year: string
  semester: string
  ects: number
  content: string
  source_url: string
}

export interface Outcome {
  id: string
  course_id: string
  code: string
  description: string
}

interface ViaLeho {
  via: "leho-mcp"
  tool: string
  guard_events: GuardEvent[]
}

export interface CoursesResponse extends ViaLeho {
  courses: Course[]
}

export interface OutcomesResponse extends ViaLeho {
  outcomes: Outcome[]
}

export interface GapCourse {
  course_id: string
  name: string
  chunk_id: string
  similarity: number
}

export interface GapPlanItem {
  gap: string
  courses: GapCourse[]
  projects: string[]
}

export interface PrepareQuestion {
  question: string
  requirement: string
}

export interface PreparePlan {
  gaps: GapPlanItem[]
  questions: PrepareQuestion[]
  guard_events: GuardEvent[]
}

export interface PrepareFeedback {
  allowed: boolean
  feedback: string | null
  guard_events: GuardEvent[]
}

export interface TrainLeg {
  departure: string
  departure_station: string
  departure_platform: string
  arrival: string
  arrival_station: string
  arrival_platform: string
  duration_minutes: number
  transfers: number
  train: string
  departure_delay_minutes: number
  canceled: boolean
}

export interface TripPlan {
  via: "irail-mcp"
  plan: { latest_arrival_wanted: string; recommended: TrainLeg | null; backup: TrainLeg | null; note: string }
  guard_events: GuardEvent[]
}

export interface EvidencedLine {
  text: string
  chunk_ids: string[]
}

export interface ApplicationDraft {
  draft: {
    cv_highlights: EvidencedLine[]
    email_subject: string
    email_paragraphs: EvidencedLine[]
    dropped: { text: string; reason: string }[]
    markdown: string
  }
  guard_events: GuardEvent[]
}

export interface DraftEvidenceLine {
  line: string
  supported: boolean
  source: string
}

export type DraftStreamEvent =
  | { type: "subject"; text: string }
  | { type: "paragraph_delta"; index: number; text: string }
  | { type: "paragraph_done"; index: number; chunk_ids: string[] }
  | { type: "highlight"; text: string; chunk_ids: string[] }
  | { type: "fallback" }
  | { type: "evidence"; lines: DraftEvidenceLine[]; draft: ApplicationDraft["draft"]; guard_events?: GuardEvent[] }
  | { type: "done"; timings: { first_token_ms: number; total_ms: number; evidence_ms: number } }
  | { type: "error"; message: string }

/** Intent Builder answers (#11). Every value comes from `choices`. */
export interface Preferences {
  target_roles: string[]
  domains: string[]
  interests: string[]
  locations: string[]
  remote_ok: boolean
  languages: string[]
  start_window: string | null
}

export interface PreferencesResponse {
  preferences: Preferences | null
  choices: Record<string, string[]>
}

export type ApplicationStatus = "saved" | "applied" | "interview" | "offer" | "rejected"

/** One tracked posting (#22). Rows the copilot saved may only have an id. */
export interface Application {
  internship_id: string
  status: ApplicationStatus
  title: string
  company: string
  city: string
  url: string
  updated: string | null
}

export interface ApplicationsResponse {
  applications: Application[]
  statuses: ApplicationStatus[]
}
