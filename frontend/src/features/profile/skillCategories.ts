import type { SkillEvidence } from "../../types.ts"

export const CATEGORY_ORDER = ["languages", "frameworks", "cloud", "spoken", "other"] as const

export type SkillCategoryId = (typeof CATEGORY_ORDER)[number]

export const CATEGORY_LABEL: Record<SkillCategoryId, string> = {
  languages: "Languages",
  frameworks: "Frameworks",
  cloud: "Cloud & DevOps",
  spoken: "Spoken",
  other: "Other",
}

/** Known names, matched case-insensitively. Anything else is Other. */
const NAMES: Record<Exclude<SkillCategoryId, "other">, readonly string[]> = {
  languages: [
    "Python", "C#", "C++", "C", "Java", "JavaScript", "TypeScript", "SQL", "HTML", "CSS",
    "R", "Go", "Rust", "Kotlin", "PHP", "Bash", "MATLAB", "Scala",
  ],
  frameworks: [
    "React", ".NET", "ASP.NET", "PyTorch", "TensorFlow", "scikit-learn", "Django", "Flask",
    "FastAPI", "Spring", "Angular", "Vue", "Next.js", "Node.js", "pandas", "NumPy",
  ],
  cloud: [
    "Azure", "AWS", "GCP", "Docker", "Kubernetes", "Linux", "Git", "GitHub", "GitLab",
    "Terraform", "Ansible", "CI/CD",
  ],
  spoken: [
    "English", "Dutch", "French", "Spanish", "German", "Italian", "Portuguese", "Arabic",
    "Nederlands", "Français", "Español", "Deutsch",
  ],
}

function fold(name: string): string {
  return name.trim().toLowerCase().replace(/\s+/g, " ")
}

export function skillCategory(name: string): SkillCategoryId {
  const folded = fold(name)
  for (const id of CATEGORY_ORDER) {
    if (id === "other") continue
    if (NAMES[id].some((known) => fold(known) === folded)) return id
  }
  return "other"
}

/** Categories that have at least one skill, in a fixed order, Other last. */
export function groupByCategory(skills: SkillEvidence[]): { id: SkillCategoryId; label: string; skills: SkillEvidence[] }[] {
  return CATEGORY_ORDER.map((id) => ({
    id,
    label: CATEGORY_LABEL[id],
    skills: skills.filter((skill) => skillCategory(skill.name) === id),
  })).filter((group) => group.skills.length > 0)
}
