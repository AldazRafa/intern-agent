export type LandingIcon =
  | "fileSearch"
  | "shuffle"
  | "eyeOff"
  | "quote"
  | "shield"
  | "cpu"
  | "lock"
  | "scale"
  | "database"

export interface Card {
  icon: LandingIcon
  title: string
  body: string
}

export interface Step {
  id: "profile" | "courses" | "matches" | "prepare"
  title: string
  body: string
}

export interface Timing {
  label: string
  seconds: number
  display: string
  slow?: boolean
}

export const APP_HREF = "/"
export const REPO_URL = "https://github.com/AldazRafa/intern-agent"

export const nav = [
  { href: "#how", label: "How it works" },
  { href: "#trust", label: "Trust" },
  { href: "#hood", label: "Under the hood" },
] as const

export const hero = {
  pill: "Howest · CTAI · GenAI project",
  title: "From CV to internship, with every claim backed by evidence.",
  sub: "InternAgent reads your CV and your courses, builds a skill passport where every skill points to a quote, and ranks internships with a score you can read line by line.",
  primary: "Open the app",
  secondary: "See how it works",
}

export const problem = {
  eyebrow: "The problem",
  title: "Internship hunting is noisy",
  cards: [
    { icon: "fileSearch", title: "Skills get lost", body: "What you learned in courses rarely makes it onto your CV in words a company searches for." },
    { icon: "shuffle", title: "Matching is a guess", body: "Job boards rank on keywords alone and do not tell you why a posting fits." },
    { icon: "eyeOff", title: "AI makes things up", body: "A plain chatbot happily invents skills and experience you do not have." },
  ] satisfies Card[],
}

export const how = {
  eyebrow: "How it works",
  title: "Four steps, one passport",
  steps: [
    { id: "profile", title: "Profile", body: "Upload your CV. One model call proposes skills, and each one is kept only if its quote is really in the CV." },
    { id: "courses", title: "Courses", body: "Pick your Howest CTAI courses from the catalog. Their learning outcomes add skills with the course as the source." },
    { id: "matches", title: "Matches", body: "Hybrid search finds postings, then a fixed formula scores them and the model explains the fit." },
    { id: "prepare", title: "Prepare", body: "Draft a motivation letter and practise interview questions for the posting you choose." },
  ] satisfies Step[],
}

export const trust = {
  eyebrow: "Trust",
  title: "Built so you can check it",
  cards: [
    { icon: "quote", title: "Evidence check", body: "A skill or draft line without a matching quote is removed, and the app shows you what was removed." },
    { icon: "shield", title: "Guardrails", body: "Input, topic, ingestion, tool and output checks, with a local judge model for the risky cases." },
    { icon: "cpu", title: "Local or cloud", body: "Runs on Ollama by default. Claude is optional for chat and falls back to the local model." },
    { icon: "eyeOff", title: "Untrusted text stays data", body: "CVs, postings and tool results are wrapped, so instructions inside them are never followed." },
    { icon: "scale", title: "Transparent scoring", body: "The match percent is a weighted sum of five parts, and every part is shown." },
    { icon: "lock", title: "Your data stays yours", body: "Embeddings, search and the judge always run on your machine. With the default local model, your CV never leaves it." },
  ] satisfies Card[],
}

export const hood = {
  eyebrow: "Under the hood",
  title: "Retrieval first, language model last",
  pipeline: ["CV", "Passport", "Embeddings + BM25", "RRF", "Score", "Explanation"],
  formula: [
    { label: "Skills", weight: 0.4 },
    { label: "Semantic", weight: 0.25 },
    { label: "Interests", weight: 0.15 },
    { label: "Location", weight: 0.1 },
    { label: "Experience", weight: 0.1 },
  ],
  timings: [
    { label: "Embed", seconds: 2.3, display: "2.3 s" },
    { label: "Vector search", seconds: 0.015, display: "0.015 s" },
    { label: "Keyword search", seconds: 0.012, display: "0.012 s" },
    { label: "Scoring", seconds: 0.003, display: "0.003 s" },
    { label: "LLM explanations", seconds: 9.8, display: "~9.8 s", slow: true },
  ] satisfies Timing[],
  timingCaption: "Search is milliseconds. Waiting is the language model writing.",
  tech: ["React", "Vite", "Tailwind", "FastAPI", "Pydantic", "Ollama", "Chroma", "BM25", "FastMCP"],
}

export const cta = {
  title: "Ready to see your passport?",
  button: "Open the app",
}

export const footer = {
  text: "InternAgent · Howest CTAI GenAI project 2026 · Rafael Aldaz & Aghasalim Mustafazada",
  repoLabel: "GitHub repository",
}

export const landingContent = { nav, hero, problem, how, trust, hood, cta, footer }
