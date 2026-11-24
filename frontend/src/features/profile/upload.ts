import { ApiError, postPassport, type ExtraSources } from "../../api.ts"
import { useGuardLog } from "../../store/guards.ts"
import { useSession } from "../../store/session.ts"
import { acceptedFile } from "./evidence.ts"

// Only the newest upload may write the session. It outlives the page, so it is not page state.
let latestUpload = 0

/** Optional sources picked on the start page. Every CV upload, also a replace, sends them. */
export const extraSources: ExtraSources = {}

/** Send one CV and put the passport, or the error, in the session. */
export async function uploadCv(file: File): Promise<void> {
  const session = useSession.getState()
  if (!acceptedFile(file.name)) {
    session.failUpload("Upload a PDF or a .txt file.")
    return
  }
  const upload = ++latestUpload
  session.startUpload()
  try {
    const response = await postPassport(file, null, extraSources)
    useGuardLog.getState().log("passport", response.guard_events)
    if (upload !== latestUpload) return
    useSession.getState().setPassport(response.passport, response.guard_events)
  } catch (caught) {
    if (upload !== latestUpload) return
    useSession
      .getState()
      .failUpload(caught instanceof ApiError ? caught.message : "The passport request failed.")
  }
}

/** The clean fictional CV that ships with the app. */
export async function uploadSampleCv(): Promise<void> {
  const response = await fetch("/fixtures/lotte_vermeulen_en.txt")
  if (!response.ok) {
    useSession.getState().failUpload("The sample CV is missing.")
    return
  }
  await uploadCv(new File([await response.text()], "lotte_vermeulen.txt", { type: "text/plain" }))
}
