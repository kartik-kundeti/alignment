import { ArrowUp, BookOpen, ChevronDown, Database, ExternalLink, Loader2, Search, Sparkles, Users } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'

import { useDataset } from '@/lib/dataset'
import { api, type AgentAnswer, type AgentCitation, type AgentStep, type ChatTurn } from '@/lib/api'
import { cn } from '@/lib/utils'

/** "Ask your data": the Team Diagnostic agent (DECISIONS.md H1). The model picks its own tools (group lookup,
 *  read-only SQL, research search) and every research citation is checked by the server before it is shown. */

type Entry = { question: string; answer?: AgentAnswer; error?: string }

const SUGGESTIONS = [
  'Which teams are furthest below the company on recognition?',
  'What should the manager of this team focus on first, and why?',
  'How do Sales and Finance compare on knowing what is expected?',
  'What does Gallup suggest for a team conversation about survey results?',
  'What is the evidence behind recognition as a focus area, and how strong is it?',
]

export function AskPanel({ context }: { context: string }) {
  const [entries, setEntries] = useState<Entry[]>([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  const ds = useDataset()?.id ?? ''
  useEffect(() => { setEntries([]) }, [ds])   // a new data set starts a new conversation

  useEffect(() => { if (entries.length) end.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }) }, [entries])

  async function ask(q: string) {
    const question = q.trim()
    if (!question || busy) return
    const history: ChatTurn[] = entries.flatMap((e) => e.answer ? [{ role: 'user' as const, content: e.question }, { role: 'assistant' as const, content: e.answer.answer }] : [])
    setEntries((xs) => [...xs, { question }])
    setText('')
    setBusy(true)
    try {
      const answer = await api.ask(question, history, context, ds)
      setEntries((xs) => xs.map((e, i) => (i === xs.length - 1 ? { ...e, answer } : e)))
    } catch (err) {
      setEntries((xs) => xs.map((e, i) => (i === xs.length - 1 ? { ...e, error: (err as Error).message } : e)))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="rounded-3xl bg-white p-6 ring-1 ring-navy/10 md:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-full bg-navy text-brand-gold"><Sparkles className="size-5" /></span>
          <div>
            <h2 className="text-xl font-semibold tracking-tight text-fg">Ask your data</h2>
            <p className="text-sm text-ink">Answers come from the survey results, our communication research and Gallup, with every step shown.</p>
          </div>
        </div>
        {entries.length > 0 && !busy && (
          <button onClick={() => setEntries([])} className="text-sm font-medium text-fg hover:text-brand-accent">Clear conversation</button>
        )}
      </div>

      {entries.length > 0 && (
        <div className="mt-6 space-y-8">
          {entries.map((e, i) => (
            <div key={i} className="space-y-4">
              <div className="flex justify-end"><p className="max-w-[85%] rounded-2xl rounded-br-md bg-navy px-4 py-2.5 text-[15px] text-white">{e.question}</p></div>
              {e.answer ? <Answer a={e.answer} /> : e.error ? (
                <p className="rounded-xl bg-brand-red/10 px-4 py-3 text-sm text-brand-red">{e.error}</p>
              ) : (
                <p className="flex items-center gap-2 text-sm text-ink"><Loader2 className="size-4 animate-spin" /> Checking the data and the research…</p>
              )}
            </div>
          ))}
          <div ref={end} />
        </div>
      )}

      {entries.length === 0 && (
        <div className="mt-6 flex flex-wrap gap-2">
          {SUGGESTIONS.map((s) => (
            <button key={s} onClick={() => ask(s)} className="rounded-full px-3.5 py-2 text-left text-sm text-fg ring-1 ring-navy/15 transition-colors hover:bg-navy/5">{s}</button>
          ))}
        </div>
      )}

      <form onSubmit={(ev) => { ev.preventDefault(); ask(text) }} className="mt-6 flex items-end gap-2 rounded-2xl p-2 ring-1 ring-navy/15 focus-within:ring-2 focus-within:ring-brand-accent/40">
        <textarea value={text} onChange={(ev) => setText(ev.target.value)} rows={1} maxLength={2000}
          onKeyDown={(ev) => { if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); ask(text) } }}
          placeholder="Ask about any team, department or area" aria-label="Your question"
          className="max-h-40 min-h-10 flex-1 resize-none bg-transparent px-3 py-2 text-[15px] text-fg outline-none placeholder:text-hint" />
        <button type="submit" disabled={busy || !text.trim()} aria-label="Ask"
          className="grid size-10 shrink-0 place-items-center rounded-full bg-navy text-white transition-opacity disabled:cursor-not-allowed disabled:bg-transparent disabled:text-fg disabled:ring-1 disabled:ring-navy/40">
          {busy ? <Loader2 className="size-4 animate-spin" /> : <ArrowUp className="size-4" />}
        </button>
      </form>
      <p className="mt-2 text-xs text-note">Team-level results only. Groups under 4 people are never shown, and no answer identifies a person.</p>
    </section>
  )
}

/** Answer text with [W17-3] markers turned into numbered source links, then the sources and the agent's steps. */
function Answer({ a }: { a: AgentAnswer }) {
  const order = a.citations.map((c) => c.id)
  const parts = a.answer.split(/(\[[A-Z][A-Za-z0-9]*-[\w-]+\])/g)
  return (
    <div className="space-y-4">
      {a.general_guidance && (
        <span className="inline-flex rounded-full bg-navy/5 px-3 py-1 text-xs font-semibold text-ink">Includes general guidance, not from our sources</span>
      )}
      <div className="whitespace-pre-line text-[15px] leading-relaxed text-fg">
        {parts.map((p, i) => {
          const id = p.match(/^\[(.+)\]$/)?.[1]
          const n = id ? order.indexOf(id) + 1 : 0
          return id && n ? <a key={i} href={`#src-${id}`} className="mx-0.5 align-super text-[11px] font-semibold text-brand-accent">{n}</a> : <Bold key={i} text={p} />
        })}
      </div>
      {a.citations.length > 0 && (
        <ol className="space-y-2">
          {a.citations.map((c, i) => <Source key={c.id} c={c} n={i + 1} />)}
        </ol>
      )}
      <Steps steps={a.steps} warnings={a.warnings} />
    </div>
  )
}

/** Renders **bold** from the model's answer; everything else stays plain text (no HTML is ever injected). */
function Bold({ text }: { text: string }) {
  return <>{text.split(/(\*\*[^*]+\*\*)/g).map((t, i) => t.startsWith('**') && t.endsWith('**') && t.length > 4
    ? <strong key={i} className="font-semibold">{t.slice(2, -2)}</strong> : <span key={i}>{t.replaceAll('**', '')}</span>)}</>
}

function Source({ c, n }: { c: AgentCitation; n: number }) {
  const [open, setOpen] = useState(false)
  return (
    <li id={`src-${c.id}`} className="rounded-xl ring-1 ring-navy/10">
      <button onClick={() => setOpen(!open)} className="flex w-full items-start gap-3 px-4 py-2.5 text-left">
        <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-brand-accent/10 text-[11px] font-semibold text-brand-accent">{n}</span>
        <span className="flex-1 text-sm text-fg">{c.citation}{c.section && !c.page ? <span className="text-ink">, {c.section}</span> : null}</span>
        <ChevronDown className={cn('mt-0.5 size-4 shrink-0 text-ink transition-transform', open && 'rotate-180')} />
      </button>
      {open && (
        <div className="border-t border-navy/10 px-4 py-3 pl-12">
          <p className="text-sm leading-relaxed text-ink">{c.text}</p>
          {c.url && <a href={c.url} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-brand-accent hover:underline">Open the article <ExternalLink className="size-3" /></a>}
        </div>
      )}
    </li>
  )
}

const TOOL: Record<string, { label: string; icon: ReactNode }> = {
  list_groups: { label: 'Listed the groups', icon: <Users className="size-3.5" /> },
  get_group: { label: 'Looked up', icon: <Users className="size-3.5" /> },
  run_sql: { label: 'Queried the data', icon: <Database className="size-3.5" /> },
  search_research: { label: 'Searched the research', icon: <Search className="size-3.5" /> },
  get_area_research: { label: 'Read the research on', icon: <BookOpen className="size-3.5" /> },
}

function Steps({ steps, warnings }: { steps: AgentStep[]; warnings: string[] }) {
  const [open, setOpen] = useState(false)
  if (!steps.length && !warnings.length) return null
  return (
    <div>
      <button onClick={() => setOpen(!open)} className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.14em] text-fg hover:text-brand-accent">
        How this answer was found ({steps.length} {steps.length === 1 ? 'step' : 'steps'})
        <ChevronDown className={cn('size-3.5 transition-transform', open && 'rotate-180')} />
      </button>
      {open && (
        <ol className="mt-3 space-y-2 border-l-2 border-navy/10 pl-4">
          {steps.map((s, i) => (
            <li key={i} className="text-sm text-fg">
              <span className="inline-flex items-center gap-1.5 font-medium">{TOOL[s.tool]?.icon}{TOOL[s.tool]?.label ?? s.tool}</span>
              {s.tool === 'get_group' && <span> {String(s.input.name)}</span>}
              {s.tool === 'get_area_research' && <span> {String(s.input.area)}</span>}
              {s.tool === 'search_research' && <span className="text-ink"> “{String(s.input.query)}”</span>}
              <span className="text-ink"> → {s.summary}</span>
              {s.tool === 'run_sql' && <pre className="mt-1 overflow-x-auto rounded-lg bg-navy/[0.04] px-3 py-2 font-mono text-xs whitespace-pre-wrap text-ink">{String(s.input.query)}</pre>}
            </li>
          ))}
          {warnings.map((w) => <li key={w} className="text-sm text-brand-red">{w}</li>)}
        </ol>
      )}
    </div>
  )
}
