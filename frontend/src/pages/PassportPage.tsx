import { CircleAlert } from "lucide-react"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx"
import { Button } from "@/components/ui/button.tsx"
import { Input } from "@/components/ui/input.tsx"
import { Dropzone } from "../features/profile/Dropzone.tsx"
import { LoadingSteps } from "../features/profile/LoadingSteps.tsx"
import { PassportView } from "../features/profile/PassportView.tsx"
import { extraSources, uploadCv, uploadSampleCv } from "../features/profile/upload.ts"
import { useSession } from "../store/session.ts"

export function PassportPage() {
  const passport = useSession((state) => state.passport)
  const events = useSession((state) => state.passportEvents)
  const status = useSession((state) => state.passportStatus)
  const error = useSession((state) => state.passportError)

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
        <label htmlFor="linkedin" className="block text-sm font-medium">
          LinkedIn data export (optional)
        </label>
        <Input
          id="linkedin"
          type="file"
          accept=".zip,application/zip"
          aria-describedby="linkedin-help"
          className="max-w-xs"
          onChange={(event) => {
            extraSources.linkedin = event.target.files?.[0] ?? null
          }}
        />
        <p id="linkedin-help" className="text-sm text-muted-foreground">
          The zip from LinkedIn&apos;s &quot;Get a copy of your data&quot;. Pick it before the CV; it is read with it.
        </p>
      </div>
      <div className="space-y-1">
        <label htmlFor="github" className="block text-sm font-medium">
          GitHub username (optional)
        </label>
        <Input
          id="github"
          placeholder="lotte-vermeulen"
          autoComplete="off"
          spellCheck={false}
          defaultValue={extraSources.github ?? ""}
          aria-describedby="github-help"
          className="max-w-xs"
          onChange={(event) => {
            extraSources.github = event.target.value
          }}
        />
        <p id="github-help" className="text-sm text-muted-foreground">
          Your public, non-fork repos become extra evidence. Type it before the CV; no GitHub login.
        </p>
      </div>
    </section>
  )
}
