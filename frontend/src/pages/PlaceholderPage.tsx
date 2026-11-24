export function PlaceholderPage({ title, text }: { title: string; text: string }) {
  return (
    <section className="space-y-2">
      <h2 className="text-2xl font-semibold">{title}</h2>
      <p className="text-sm text-muted-foreground">{text}</p>
    </section>
  )
}
