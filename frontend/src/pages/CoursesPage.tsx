import { useEffect, useState } from "react"
import { CircleAlert, ExternalLink, Plug } from "lucide-react"
import { ApiError, getCourses, getGrades, getOutcomes } from "../api.ts"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion.tsx"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx"
import { Badge } from "@/components/ui/badge.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Skeleton } from "@/components/ui/skeleton.tsx"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group.tsx"
import { bySemester, gapsCovered, gradesFor, safeLink } from "../features/courses/courses.ts"
import { useGuardLog } from "../store/guards.ts"
import { useSession, type CourseYear } from "../store/session.ts"
import { useUi } from "../store/ui.ts"
import type { Course, Grade, Outcome } from "../types.ts"

type Load<T> = { status: "loading" } | { status: "error"; message: string } | { status: "ok"; data: T }

function message(caught: unknown): string {
  return caught instanceof ApiError ? caught.message : "The API is not reachable."
}

export function CoursesPage() {
  const year = useSession((state) => state.courseYear)
  const setYear = useSession((state) => state.setCourseYear)
  const hints = useSession((state) => state.matches).flatMap((match) => match.course_hints)
  const demoMode = useUi((state) => state.health.demoMode)
  const [courses, setCourses] = useState<Load<{ courses: Course[]; tool: string }>>({ status: "loading" })
  const [grades, setGrades] = useState<Grade[]>([])
  const [attempt, setAttempt] = useState(0)
  const shown = year ?? "all"

  useEffect(() => {
    let current = true
    getCourses(shown === "all" ? null : shown)
      .then((body) => {
        if (!current) return
        useGuardLog.getState().log("courses", body.guard_events)
        setCourses({ status: "ok", data: { courses: body.courses, tool: body.tool } })
      })
      .catch((caught: unknown) => {
        if (current) setCourses({ status: "error", message: message(caught) })
      })
    return () => {
      current = false
    }
  }, [shown, attempt])

  useEffect(() => {
    if (!demoMode) return
    let current = true
    getGrades()
      .then((body) => {
        if (!current) return
        useGuardLog.getState().log("courses", body.guard_events)
        setGrades(body.grades)
      })
      .catch(() => {
        // Grades are an extra. The course list still works without them.
      })
    return () => {
      current = false
    }
  }, [demoMode, attempt])

  return (
    <section className="space-y-6">
      <div className="space-y-2">
        <h2 className="text-2xl font-semibold">Your CTAI courses</h2>
        <p className="text-sm text-muted-foreground">
          The real courses of the bachelor, from the public Howest ECTS catalog.
        </p>
        {courses.status === "ok" ? (
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <Badge variant="outline" className="border-brand/40 text-accent-foreground" title="Read through the LEHO MCP server">
              <Plug aria-hidden /> via LEHO MCP
            </Badge>
            <span className="text-muted-foreground">
              tool <code>{courses.data.tool}</code> · {courses.data.courses.length} courses
            </span>
            {demoMode && grades.length > 0 ? <Badge variant="outline">Fictional demo grades · Lotte</Badge> : null}
          </p>
        ) : null}
      </div>

      <ToggleGroup
        type="single"
        variant="outline"
        aria-label="Year"
        value={year ?? ""}
        onValueChange={(value) => {
          if (!value) return
          setCourses({ status: "loading" })
          setYear(value as CourseYear)
        }}
      >
        <ToggleGroupItem value="1ba">Year 1</ToggleGroupItem>
        <ToggleGroupItem value="2ba">Year 2</ToggleGroupItem>
        <ToggleGroupItem value="3ba">Year 3</ToggleGroupItem>
        <ToggleGroupItem value="all">All</ToggleGroupItem>
      </ToggleGroup>
      {year === null ? <p className="text-sm text-muted-foreground">Pick your year to finish this step.</p> : null}

      {courses.status === "loading" ? (
        <div role="status" className="space-y-2">
          <span className="sr-only">Loading courses</span>
          {[0, 1, 2, 3, 4, 5].map((index) => (
            <Skeleton key={index} className="h-12 rounded-lg" />
          ))}
        </div>
      ) : courses.status === "error" ? (
        <Alert variant="destructive">
          <CircleAlert />
          <AlertTitle>The courses could not be loaded.</AlertTitle>
          <AlertDescription>
            <p>{courses.message}</p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="mt-2"
              onClick={() => {
                setCourses({ status: "loading" })
                setAttempt((count) => count + 1)
              }}
            >
              Try again
            </Button>
          </AlertDescription>
        </Alert>
      ) : courses.data.courses.length === 0 ? (
        <p>No courses for this year in the catalog.</p>
      ) : (
        bySemester(courses.data.courses).map((group) => (
          <section key={group.semester} className="space-y-2">
            <h3 className="text-lg font-semibold">Semester {group.semester}</h3>
            <Accordion type="single" collapsible className="rounded-xl border bg-card px-4">
              {group.courses.map((course) => (
                <CourseRow
                  key={course.id}
                  course={course}
                  grades={gradesFor(grades, course.id)}
                  covers={gapsCovered(hints, course.id)}
                />
              ))}
            </Accordion>
          </section>
        ))
      )}
    </section>
  )
}

function CourseRow({ course, grades, covers }: { course: Course; grades: Grade[]; covers: string[] }) {
  const link = safeLink(course.source_url)
  return (
    <AccordionItem value={course.id}>
      <AccordionTrigger>
        <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-left">
          <span className="font-medium">{course.name}</span>
          <span className="text-sm font-normal text-muted-foreground">
            {course.ects} ECTS · {course.year}
          </span>
          {covers.map((skill) => (
            <Badge key={skill} variant="outline" className="border-flag/40 bg-flag-bg text-flag">
              covers your gap: {skill}
            </Badge>
          ))}
          {grades.map((grade) => (
            <Badge key={grade.assignment_id} variant="secondary">
              {grade.grade}
            </Badge>
          ))}
        </span>
      </AccordionTrigger>
      <AccordionContent className="space-y-4">
        <div className="space-y-1">
          <p className="font-medium">Content</p>
          <p className="whitespace-pre-line text-muted-foreground">{course.content}</p>
        </div>
        <Outcomes courseId={course.id} />
        {grades.length > 0 ? (
          <div className="space-y-2">
            <p className="font-medium">Grades and teacher comments (fictional demo data)</p>
            {grades.map((grade) => (
              <div key={grade.assignment_id} className="space-y-1 rounded-lg bg-muted p-3">
                <p>
                  <code className="text-xs">{grade.assignment_id}</code> · {grade.grade}
                </p>
                <ul className="space-y-1">
                  {grade.feedback.map((item, index) => (
                    <li key={`${grade.assignment_id}-${index}`} className="text-muted-foreground">
                      <span className="text-foreground">{item.author}:</span>{" "}
                      {item.removed ? (
                        <span className="text-flag">
                          Comment removed. It read like an instruction to the assistant.
                        </span>
                      ) : (
                        item.text
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        ) : null}
        {link ? (
          <a href={link} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 underline">
            ECTS sheet in the public catalog <ExternalLink className="size-3" aria-hidden />
          </a>
        ) : null}
      </AccordionContent>
    </AccordionItem>
  )
}

/** Learning outcomes are fetched when a course is opened, through get_course_outcomes. */
function Outcomes({ courseId }: { courseId: string }) {
  const [outcomes, setOutcomes] = useState<Load<Outcome[]>>({ status: "loading" })
  useEffect(() => {
    let current = true
    getOutcomes(courseId)
      .then((body) => {
        if (!current) return
        useGuardLog.getState().log("courses", body.guard_events)
        setOutcomes({ status: "ok", data: body.outcomes })
      })
      .catch((caught: unknown) => {
        if (current) setOutcomes({ status: "error", message: message(caught) })
      })
    return () => {
      current = false
    }
  }, [courseId])
  return (
    <div className="space-y-1">
      <p className="font-medium">Learning outcomes</p>
      {outcomes.status === "loading" ? (
        <Skeleton className="h-10 rounded-lg" />
      ) : outcomes.status === "error" ? (
        <p className="text-destructive">{outcomes.message}</p>
      ) : (
        <ul className="space-y-1">
          {outcomes.data.map((outcome) => (
            <li key={outcome.id} className="text-muted-foreground">
              <code className="text-xs text-foreground">{outcome.code}</code> {outcome.description}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
