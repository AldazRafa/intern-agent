import { useState, type DragEvent } from "react"
import { Upload } from "lucide-react"
import { cn } from "cn"

const ACCEPT = ".pdf,.txt,application/pdf,text/plain"

/** A real file input under a label, so it works with the keyboard and with drag and drop. */
export function Dropzone({ onFile }: { onFile: (file: File) => void }) {
  const [over, setOver] = useState(false)

  function onDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setOver(false)
    const file = event.dataTransfer.files[0]
    if (file) onFile(file)
  }

  return (
    <label
      onDragOver={(event) => {
        event.preventDefault()
        setOver(true)
      }}
      onDragLeave={() => setOver(false)}
      onDrop={onDrop}
      className={cn(
        "flex h-40 cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-muted-foreground/40 bg-card text-center transition-colors hover:border-brand focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/50",
        over && "border-brand bg-accent",
      )}
    >
      <Upload className="size-5 text-muted-foreground" aria-hidden />
      <span className="font-medium">Drop a PDF or .txt here, or browse</span>
      <span className="text-sm text-muted-foreground">Fictional CVs only. With the Claude option the CV text is sent to the Claude API.</span>
      <input
        type="file"
        name="cv"
        accept={ACCEPT}
        className="sr-only"
        onChange={(event) => {
          const file = event.target.files?.[0]
          event.target.value = ""
          if (file) onFile(file)
        }}
      />
    </label>
  )
}
