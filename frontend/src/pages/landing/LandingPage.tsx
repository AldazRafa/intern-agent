import { useEffect, useRef, useState, type ReactNode } from "react"
import { Link } from "react-router"
import {
  ArrowRight,
  Cpu,
  Database,
  EyeOff,
  FileSearch,
  Lock,
  Quote,
  Scale,
  ShieldCheck,
  Shuffle,
  type LucideIcon,
} from "lucide-react"
import { APP_HREF, REPO_URL, cta, footer, hero, hood, how, nav, problem, trust, type LandingIcon, type Step } from "./landingContent.ts"

const ICONS: Record<LandingIcon, LucideIcon> = {
  fileSearch: FileSearch,
  shuffle: Shuffle,
  eyeOff: EyeOff,
  quote: Quote,
  shield: ShieldCheck,
  cpu: Cpu,
  lock: Lock,
  scale: Scale,
  database: Database,
}

const primaryBtn =
  "inline-flex items-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-sm font-medium text-white shadow-sm transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand dark:text-slate-950"
const ghostBtn =
  "inline-flex items-center gap-2 rounded-lg border bg-background px-4 py-2.5 text-sm font-medium transition hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
const card = "landing-card rounded-xl border bg-card p-5 shadow-sm"

export function LandingPage() {
  const [scrolled, setScrolled] = useState(false)
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8)
    onScroll()
    window.addEventListener("scroll", onScroll, { passive: true })
    return () => window.removeEventListener("scroll", onScroll)
  }, [])

  return (
    <div className="landing min-h-svh bg-background text-foreground">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-background focus:px-3 focus:py-2">
        Skip to content
      </a>
      <header
        className={`sticky top-0 z-40 transition-colors ${scrolled ? "border-b bg-background/75 backdrop-blur-md" : "bg-transparent"}`}
      >
        <div className="mx-auto flex h-16 max-w-[1100px] items-center justify-between px-5">
          <a href="#top" className="flex items-center gap-2 font-semibold">
            <img src="/logo-mark.png" alt="" className="size-7" />
            InternAgent
          </a>
          <nav aria-label="Landing" className="flex items-center gap-1 sm:gap-4">
            {nav.map((item) => (
              <a key={item.href} href={item.href} className="hidden rounded px-2 py-1 text-sm text-muted-foreground hover:text-foreground md:inline">
                {item.label}
              </a>
            ))}
            <Link to={APP_HREF} className={primaryBtn}>
              {hero.primary}
            </Link>
          </nav>
        </div>
      </header>

      <main id="main">
        <section id="top" className="landing-grid relative overflow-hidden">
          <div aria-hidden className="landing-glow" />
          <div className="relative mx-auto grid max-w-[1100px] items-center gap-12 px-5 py-20 md:grid-cols-[1.1fr_1fr] md:py-28">
            <div>
              <span className="inline-block rounded-full border border-brand/30 bg-brand/10 px-3 py-1 text-xs font-medium text-brand">
                {hero.pill}
              </span>
              <h1 className="mt-5 text-[clamp(2.5rem,5.5vw,4rem)] font-semibold leading-[1.05] tracking-tight">{hero.title}</h1>
              <p className="mt-5 max-w-xl text-lg text-muted-foreground">{hero.sub}</p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link to={APP_HREF} className={primaryBtn}>
                  {hero.primary} <ArrowRight className="size-4" aria-hidden />
                </Link>
                <a href="#how" className={ghostBtn}>
                  {hero.secondary}
                </a>
              </div>
            </div>
            <HeroMock />
          </div>
        </section>

        <Section id="problem" eyebrow={problem.eyebrow} title={problem.title}>
          <div className="grid gap-4 md:grid-cols-3">
            {problem.cards.map((c, i) => (
              <IconCard key={c.title} {...c} delay={i} />
            ))}
          </div>
        </Section>

        <Section id="how" eyebrow={how.eyebrow} title={how.title} muted>
          <ol className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            {how.steps.map((step, i) => (
              <Reveal as="li" key={step.id} delay={i} className={card}>
                <span className="text-xs font-medium text-brand">Step {i + 1}</span>
                <h3 className="mt-1 font-semibold">{step.title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{step.body}</p>
                <StepSnippet id={step.id} />
              </Reveal>
            ))}
          </ol>
        </Section>

        <Section id="trust" eyebrow={trust.eyebrow} title={trust.title}>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {trust.cards.map((c, i) => (
              <IconCard key={c.title} {...c} delay={i % 3} />
            ))}
          </div>
        </Section>

        <Section id="hood" eyebrow={hood.eyebrow} title={hood.title} muted>
          <Reveal className={card}>
            <ol aria-label="Matching pipeline" className="flex flex-col items-stretch gap-2 md:flex-row md:items-center">
              {hood.pipeline.map((node, i) => (
                <li key={node} className="flex flex-col items-center gap-2 md:flex-1 md:flex-row">
                  <span className="w-full rounded-lg border border-brand/30 bg-brand/10 px-3 py-2 text-center text-sm font-medium">{node}</span>
                  {i < hood.pipeline.length - 1 ? (
                    <ArrowRight aria-hidden className="size-4 shrink-0 rotate-90 text-brand md:rotate-0" />
                  ) : null}
                </li>
              ))}
            </ol>
          </Reveal>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <Reveal className={card} delay={1}>
              <h3 className="font-semibold">Score formula</h3>
              <p className="mt-3 font-mono text-sm leading-relaxed">
                match ={" "}
                {hood.formula.map((part, i) => (
                  <span key={part.label}>
                    {part.weight.toFixed(2)} × <span className="text-brand">{part.label.toLowerCase()}</span>
                    {i < hood.formula.length - 1 ? " + " : ""}
                  </span>
                ))}
              </p>
            </Reveal>
            <Reveal className={card} delay={2}>
              <h3 className="font-semibold">Where the time goes</h3>
              <TimingChart />
              <p className="mt-3 text-sm text-muted-foreground">{hood.timingCaption}</p>
            </Reveal>
          </div>
          <ul aria-label="Tech stack" className="mt-6 flex flex-wrap gap-2">
            {hood.tech.map((t) => (
              <li key={t} className="rounded-full border bg-background px-3 py-1 text-xs">
                {t}
              </li>
            ))}
          </ul>
        </Section>

        <section className="px-5 py-20">
          <Reveal className="landing-cta mx-auto flex max-w-[1100px] flex-col items-center gap-6 rounded-2xl px-6 py-14 text-center text-white">
            <img src="/app-icon-512.png" alt="" className="size-20 rounded-2xl shadow-lg" />
            <h2 className="text-3xl font-semibold tracking-tight">{cta.title}</h2>
            <Link to={APP_HREF} className="inline-flex items-center gap-2 rounded-lg bg-white px-5 py-2.5 text-sm font-medium text-slate-900 transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
              {cta.button} <ArrowRight className="size-4" aria-hidden />
            </Link>
          </Reveal>
        </section>
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-[1100px] flex-col items-center justify-between gap-3 px-5 py-6 text-sm text-muted-foreground sm:flex-row">
          <p>{footer.text}</p>
          <a href={REPO_URL} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 hover:text-foreground">
            <GithubMark /> {footer.repoLabel}
          </a>
        </div>
      </footer>
    </div>
  )
}

function Section({ id, eyebrow, title, muted, children }: { id: string; eyebrow: string; title: string; muted?: boolean; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={`scroll-mt-16 px-5 py-20 ${muted ? "bg-muted/40" : ""}`}>
      <div className="mx-auto max-w-[1100px]">
        <p className="text-xs font-semibold uppercase tracking-widest text-brand">{eyebrow}</p>
        <h2 id={`${id}-title`} className="mt-2 mb-10 text-3xl font-semibold tracking-tight">
          {title}
        </h2>
        {children}
      </div>
    </section>
  )
}

function IconCard({ icon, title, body, delay }: { icon: LandingIcon; title: string; body: string; delay: number }) {
  const Icon = ICONS[icon]
  return (
    <Reveal className={card} delay={delay}>
      <span className="inline-flex size-9 items-center justify-center rounded-lg bg-brand/10 text-brand">
        <Icon className="size-5" aria-hidden />
      </span>
      <h3 className="mt-4 font-semibold">{title}</h3>
      <p className="mt-2 text-sm text-muted-foreground">{body}</p>
    </Reveal>
  )
}

function Reveal({ as = "div", delay = 0, className = "", children }: { as?: "div" | "li"; delay?: number; className?: string; children: ReactNode }) {
  const ref = useRef<HTMLElement>(null)
  const [shown, setShown] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el || typeof IntersectionObserver === "undefined") {
      setShown(true)
      return
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setShown(true)
          observer.disconnect()
        }
      },
      { threshold: 0.15 },
    )
    observer.observe(el)
    return () => observer.disconnect()
  }, [])
  const Tag = as
  return (
    <Tag
      ref={ref as never}
      className={`reveal ${shown ? "is-shown" : ""} ${className}`}
      style={{ transitionDelay: `${delay * 90}ms` }}
    >
      {children}
    </Tag>
  )
}

function HeroMock() {
  return (
    <div aria-hidden className="landing-float relative mx-auto h-[340px] w-full max-w-[420px]">
      <div className="absolute left-0 top-0 w-[82%] rounded-xl border bg-card p-4 shadow-lg">
        <p className="text-xs font-medium text-muted-foreground">Skill passport</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {["Python", "PyTorch", "Docker"].map((s) => (
            <span key={s} className="rounded-full bg-brand/10 px-2.5 py-1 text-xs font-medium text-brand">
              {s}
            </span>
          ))}
          <span className="relative rounded-full bg-brand px-2.5 py-1 text-xs font-medium text-white dark:text-slate-950">
            RAG
            <span className="absolute left-1/2 top-full z-10 mt-2 w-48 -translate-x-1/2 rounded-md border bg-popover p-2 text-[11px] font-normal text-popover-foreground shadow-md">
              <span className="block font-medium text-brand">1 source</span>
              “Built a retrieval pipeline over course notes…”
            </span>
          </span>
        </div>
        <div className="mt-16 h-2 w-2/3 rounded bg-muted" />
        <div className="mt-2 h-2 w-1/2 rounded bg-muted" />
      </div>
      <div className="absolute bottom-0 right-0 w-[72%] rounded-xl border bg-card p-4 shadow-xl">
        <div className="flex items-baseline justify-between">
          <p className="text-sm font-semibold">ML intern</p>
          <p className="text-2xl font-semibold text-brand">82%</p>
        </div>
        <div className="mt-3 space-y-2">
          {[
            ["Skills", 88],
            ["Semantic", 76],
            ["Interests", 70],
          ].map(([label, value]) => (
            <div key={label} className="text-[11px]">
              <div className="flex justify-between text-muted-foreground">
                <span>{label}</span>
                <span>{value}</span>
              </div>
              <div className="mt-1 h-1.5 rounded bg-muted">
                <div className="h-full rounded bg-brand" style={{ width: `${value}%` }} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function StepSnippet({ id }: { id: Step["id"] }) {
  const base = "mt-4 rounded-lg border bg-background p-3 text-xs"
  if (id === "profile")
    return (
      <div aria-hidden className={base}>
        <span className="rounded bg-brand/10 px-1.5 py-0.5 text-brand">Python</span> <span className="text-muted-foreground">“…in Python…”</span>
      </div>
    )
  if (id === "courses")
    return (
      <div aria-hidden className={`${base} flex items-center gap-2`}>
        <span className="size-3 rounded-sm bg-brand" /> Deep Learning
      </div>
    )
  if (id === "matches")
    return (
      <div aria-hidden className={`${base} flex justify-between`}>
        <span>Data intern</span>
        <span className="font-semibold text-brand">74%</span>
      </div>
    )
  return (
    <div aria-hidden className={`${base} text-muted-foreground`}>
      Dear hiring team, …
    </div>
  )
}

function TimingChart() {
  const max = Math.max(...hood.timings.map((t) => t.seconds))
  return (
    <dl className="mt-4 space-y-2">
      {hood.timings.map((t) => (
        <div key={t.label} className="grid grid-cols-[7.5rem_1fr_3.5rem] items-center gap-2 text-xs">
          <dt className="text-muted-foreground">{t.label}</dt>
          <div aria-hidden className="h-2 rounded bg-muted">
            <div
              className={`landing-bar h-full rounded ${t.slow ? "bg-amber-500" : "bg-brand"}`}
              style={{ width: `max(3px, ${(t.seconds / max) * 100}%)` }}
            />
          </div>
          <dd className="text-right font-mono">{t.display}</dd>
        </div>
      ))}
    </dl>
  )
}

function GithubMark() {
  return (
    <svg viewBox="0 0 16 16" className="size-4" fill="currentColor" aria-hidden>
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
    </svg>
  )
}
