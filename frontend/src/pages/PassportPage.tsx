import { useEffect, useState } from "react"
import { Check, CircleAlert, LoaderCircle, X } from "lucide-react"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Dropzone } from "../features/profile/Dropzone.tsx"
import { LoadingSteps } from "../features/profile/LoadingSteps.tsx"
import { PassportView } from "../features/profile/PassportView.tsx"
import { base } from "../api.ts"
import { extraSources, uploadCv, uploadSampleCv } from "../features/profile/upload.ts"

import { useSession } from "../store/session.ts"

type GitHubCheck = "idle" | "checking" | "found" | "not_found" | "unavailable"

export function PassportPage() {
  const passport = useSession((state) => state.passport)
  const [github, setGithub] = useState(extraSources.github ?? "")
  const [githubCheck, setGithubCheck] = useState<GitHubCheck>("idle")
  const events = useSession((state) => state.passportEvents)
  const status = useSession((state) => state.passportStatus)
  const error = useSession((state) => state.passportError)

  useEffect(() => {
    const name = github.trim()
    if (!name) {
      setGithubCheck("idle")
      return
    }
    let current = true
    setGithubCheck("checking")
    const timer = window.setTimeout(() => {
      const query = new URLSearchParams({ username: name })
      fetch(`${base}/github/check?${query}`)
        .then((response) => response.json() as Promise<{ status?: string }>)
        .then((body) => {
          if (!current) return
          if (body.status === "found") setGithubCheck("found")
          else if (body.status === "not_found" || body.status === "invalid") setGithubCheck("not_found")
          else setGithubCheck("unavailable")
        })
        .catch(() => {
          if (current) setGithubCheck("unavailable")
        })
    }, 500)
    return () => {
      current = false
      window.clearTimeout(timer)
    }
  }, [github])

  if (status === "loading") {
    return (
      <section className="space-y-6">
        <h2 className="text-2xl font-semibold">Building your passport</h2>
        <LoadingSteps />
      </section>
    )
  }

  if (passport) {
    return <PassportView passport={passport} events={events} onReplace={(file) => void uploadCv(file)} />
  }

  return (
    <section className="space-y-6">
      <div className="space-y-1">
        <h2 className="text-3xl font-semibold">Start with your CV</h2>
        <p className="text-muted-foreground">
          Upload a fictional CV. Every skill we keep has a quote from the file.
        </p>
      </div>
      {error ? (
        <Alert variant="destructive">
          <CircleAlert />
          <AlertTitle>The passport was not built.</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      <Dropzone onFile={(file) => void uploadCv(file)} />
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" variant="outline" onClick={() => void uploadSampleCv()}>
          Use the sample CV
        </Button>
        <span className="text-sm text-muted-foreground">Lotte Vermeulen, a fictional CTAI student.</span>
      </div>
      <div className="space-y-1">
        <label htmlFor="github" className="flex items-center gap-1.5 text-sm font-medium">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
            <path d="M12 .5C5.73.5.5 5.73.5 12.02c0 5.1 3.29 9.42 7.86 10.95.58.1.79-.25.79-.56 0-.28-.01-1.02-.02-2-3.2.7-3.88-1.54-3.88-1.54-.53-1.34-1.28-1.7-1.28-1.7-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.2 1.77 1.2 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.23-1.28-5.23-5.7 0-1.26.45-2.29 1.19-3.1-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.18 1.18a11 11 0 0 1 5.8 0c2.2-1.49 3.17-1.18 3.17-1.18.64 1.59.24 2.76.12 3.05.74.81 1.18 1.84 1.18 3.1 0 4.43-2.69 5.4-5.25 5.69.41.36.78 1.06.78 2.14 0 1.55-.01 2.8-.01 3.18 0 .31.21.67.8.56A10.52 10.52 0 0 0 23.5 12C23.5 5.73 18.27.5 12 .5Z" />
          </svg>
          GitHub (optional)
        </label>
        <div className="flex max-w-md items-center gap-2">
          <div className="flex h-9 min-w-0 flex-1 items-center rounded-md border bg-background px-2.5 font-mono text-sm focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/50">
            <span className="shrink-0 text-muted-foreground">github.com/</span>
            <input
              id="github"
              placeholder="username"
              autoComplete="off"
              spellCheck={false}
              value={github}
              aria-describedby="github-help"
              className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
              onChange={(event) => {
                extraSources.github = event.target.value
                setGithub(event.target.value)
              }}
            />
          </div>
          <GitHubCheckStatus status={github.trim() ? githubCheck : "idle"} />
        </div>
        <p id="github-help" className="font-mono text-xs text-muted-foreground">
          &gt; we read your public repos to back up your skills
        </p>
      </div>
    </section>
  )
}

function GitHubCheckStatus({ status }: { status: GitHubCheck }) {
  if (status === "idle") return null
  if (status === "checking") {
    return <LoaderCircle className="size-4 shrink-0 animate-spin text-muted-foreground motion-reduce:animate-none" aria-label="Checking GitHub" />
  }
  if (status === "found") {
    return (
      <span className="flex shrink-0 items-center gap-1 text-xs text-allow">
        <Check className="size-4" aria-hidden /> found
      </span>
    )
  }
  if (status === "not_found") {
    return (
      <span className="flex shrink-0 items-center gap-1 text-xs text-block/70">
        <X className="size-4" aria-hidden /> not found
      </span>
    )
  }
  return <span className="shrink-0 text-xs text-muted-foreground">couldn&apos;t check</span>
}
