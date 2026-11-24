import type { Course, CourseHint, Grade } from "../../types.ts"

export interface SemesterGroup {
  semester: string
  courses: Course[]
}

/** Courses per semester, in catalog order inside each one. */
export function bySemester(courses: Course[]): SemesterGroup[] {
  const semesters = [...new Set(courses.map((course) => course.semester))].sort()
  return semesters.map((semester) => ({
    semester,
    courses: courses.filter((course) => course.semester === semester),
  }))
}

export function gradesFor(grades: Grade[], courseId: string): Grade[] {
  return grades.filter((grade) => grade.course_id === courseId)
}

/** Missing skills from the last ranking that this course covers. */
export function gapsCovered(hints: CourseHint[], courseId: string): string[] {
  return [...new Set(hints.filter((hint) => hint.course_id === courseId).map((hint) => hint.skill))]
}

/** The catalog link is shown only when it is a plain http(s) address. */
export function safeLink(url: string): string | null {
  return /^https?:\/\//i.test(url) ? url : null
}
