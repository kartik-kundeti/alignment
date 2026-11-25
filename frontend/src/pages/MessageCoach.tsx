import { ArrowRight, Check, ChevronDown, Copy, Loader2, MessageSquare, RotateCcw, Send, SlidersHorizontal, Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'

import { Container, PageHero } from '@/components/Layout'
import { TeamFocusPicker } from '@/components/TeamFocusPicker'
import { Textarea } from '@/components/ui/textarea'
import { api, type Dimension, type Judge, type StartResult, type Version } from '@/lib/api'
import type { TeamFocus } from '@/lib/teamFocus'
import { cn } from '@/lib/utils'

/** Message Coach, one smart screen (DECISIONS.md H1 row 17). The manager pastes a message and gets a finished, scored
 *  version first. Everything else (the other version, quick edits, the chat, the scores, what to improve) is one tap
 *  away and works on the same session, which is kept in this browser tab so a refresh does not lose it. */

const LABELS: Record<string, { text: string; tone: string }> = {
  good: { text: 'Good', tone: 'text-brand-green' },
  borderline: { text: 'Borderline', tone: 'text-[#9a6c0e]' },
  needs_work: { text: 'Needs work', tone: 'text-brand-red' },
  pending: { text: 'Pending', tone: 'text-ink' },
}
const lb = (l: string | null | undefined) => (l && LABELS[l]) || { text: 'Not scored', tone: 'text-ink' }
const dimName = (key: string) => { const w = key.split('_').slice(1).join(' '); return w.charAt(0).toUpperCase() + w.slice(1) }

const MARK = /(\[\[[^[\]|]+\|[^[\]]+\]\])/g
const parseMark = (m: string) => { const [v, l] = m.slice(2, -2).split('|'); return { value: v, label: l } }
const fill = (t: string) => t.replace(/\[\[([^[\]|]+)\|[^[\]]+\]\]/g, '$1')
const marks = (t: string) => (t.match(MARK) ?? []).map(parseMark)

type Turn = { role: 'user' | 'assistant'; content: string }
type Session = StartResult & { current: number; history: Turn[]; askNew: boolean; team_focus?: TeamFocus | null }
const KEY = 'commsalign-coach-session'

function loadSession(): Session | null {
  try { const raw = sessionStorage.getItem(KEY); return raw ? (JSON.parse(raw) as Session) : null } catch { return null }
}

export default function MessageCoach() {
  // A draft or a team focus area can arrive from another page (the action plan's links, H1 row 18).
  const incoming = (useLocation().state ?? {}) as { draft?: string; teamFocus?: TeamFocus; type?: 'task_instruction' | 'performance_feedback' }
  const fresh = !!(incoming.draft || incoming.teamFocus)
  const [draft, setDraft] = useState(incoming.draft ?? (fresh ? '' : loadSession()?.draft ?? ''))
  const [session, setSession] = useState<Session | null>(() => (fresh ? null : loadSession()))
  const [teamFocus, setTeamFocus] = useState<TeamFocus | null>(incoming.teamFocus ?? (fresh ? null : loadSession()?.team_focus ?? null))
  const [working, setWorking] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [kind, setKind] = useState<'auto' | 'task_instruction' | 'performance_feedback'>(incoming.type ?? 'auto')

  useEffect(() => { try { if (session) sessionStorage.setItem(KEY, JSON.stringify(session)); else sessionStorage.removeItem(KEY) } catch { /* storage blocked */ } }, [session])

  async function improve(opts: { type?: string; newTask?: boolean } = {}) {
    setError(null); setWorking('Starting…')
    try {
      const type = opts.type ?? (kind === 'auto' ? undefined : kind)
      const r = await api.start({ draft, message_type: type, new_task: opts.newTask, team_focus: teamFocus }, setWorking)
      setSession({ ...r, current: 0, history: [], askNew: !!r.ask_new_task, team_focus: teamFocus })
    } catch (e) { setError((e as Error).message) } finally { setWorking(null) }
  }

  return (
    <>
      <PageHero eyebrow="Message Coach" title="Write the message once. Write it well.">
        Paste a task instruction or a piece of feedback before you send it. You get a clearer version, scored against workplace research, ready to copy.
      </PageHero>

      <Container className="py-14">
        <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div>
          <div className="mb-4 flex flex-wrap items-center gap-3">
            <span className="text-[15px] font-medium text-fg">This message is</span>
            <div className="inline-flex rounded-full p-1 ring-1 ring-navy/25" role="radiogroup" aria-label="Message type">
              {([['auto', 'Let the coach decide'], ['task_instruction', 'A task instruction'], ['performance_feedback', 'Performance feedback']] as const).map(([k, label]) => (
                <button key={k} role="radio" aria-checked={kind === k} onClick={() => setKind(k)}
                  className={cn('rounded-full px-4 py-1.5 text-sm font-medium transition-colors', kind === k ? 'bg-navy text-white' : 'text-fg hover:text-brand-accent')}>
                  {label}
                </button>
              ))}
            </div>
          </div>
          <Textarea value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Paste the message you are about to send…"
            className="min-h-40 resize-y rounded-2xl border-navy/15 bg-white p-6 text-[17px] leading-relaxed shadow-none focus-visible:ring-brand-accent/30" />
          <div className="mt-5 flex flex-wrap items-center gap-5">
            <button onClick={() => improve()} disabled={!!working || draft.trim().length < 10}
              className="inline-flex items-center gap-2 rounded-full bg-navy px-7 py-3.5 font-medium text-white transition-colors hover:bg-navy/90 disabled:cursor-not-allowed disabled:bg-transparent disabled:text-fg disabled:ring-1 disabled:ring-navy/40">
              {working ? <Loader2 className="size-4 animate-spin" /> : <Sparkles className="size-4" />}{working ?? 'Improve my message'}
            </button>
            <span className="text-sm text-note">Sent to the GW-provided model. Do not paste regulated or restricted data.</span>
          </div>
          <TeamFocusPicker value={teamFocus} onChange={(f, t) => { setTeamFocus(f); if (f && t) setKind(t) }} />
          {error && <p className="mt-5 text-brand-red">{error}</p>}
        </div>
        <WhatGetsChecked />
        </div>
      </Container>

      {session && !working && (
        <section className="border-t border-navy/10 bg-white py-14">
          <Container>
            <Result s={session} set={setSession} restart={improve} reset={() => { setSession(null); setDraft(''); setTeamFocus(null) }} />
          </Container>
        </section>
      )}
    </>
  )
}

function Result({ s, set, restart, reset }: { s: Session; set: (s: Session) => void; restart: (o?: { type?: string; newTask?: boolean }) => void; reset: () => void }) {
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [editing, setEditing] = useState<{ mark: string; value: string } | null>(null)
  const [copied, setCopied] = useState<'ok' | 'warn' | null>(null)
  const [focus, setFocus] = useState<string[]>(s.focus ?? [])

  if (s.type === 'other' || !s.versions || !s.judge) return <p className="max-w-3xl text-lg text-fg">{s.note ?? 'This message could not be scored.'}</p>
  const v = s.versions[s.current]
  const left = marks(v.text)
  const otherType = s.type === 'task_instruction' ? 'performance_feedback' : 'task_instruction'

  const updateVersion = (patch: Partial<Version>) => set({ ...s, versions: s.versions!.map((x, i) => (i === s.current ? { ...x, ...patch } : x)) })

  async function ask(message: string) {
    if (busy) return
    setBusy('Working on it…'); setError(null); setCopied(null)
    try {
      const r = await api.refine({ message_type: s.type, text: v.text, judge: v.judge, history: s.history }, message, setBusy)
      set({ ...s, history: r.history as Turn[], versions: s.versions!.map((x, i) => (i === s.current ? { ...x, text: r.text, judge: r.judge } : x)) })
    } catch (e) { setError((e as Error).message) } finally { setBusy(null) }
  }

  async function rewrite() {
    setBusy('Writing two new versions…'); setError(null)
    try {
      const vs = await api.versions({ draft: s.draft, message_type: s.type, judge: s.judge!, focus, new_task: !!s.new_task, team_focus: s.team_focus ?? null }, setBusy)
      set({ ...s, versions: vs, current: 0, focus })
    } catch (e) { setError((e as Error).message) } finally { setBusy(null) }
  }

  async function rescore(text: string) {
    setBusy('Rescoring…')
    try { updateVersion({ text, judge: await api.rescore(fill(text), s.type) }) } catch (e) { setError((e as Error).message) } finally { setBusy(null) }
  }

  function saveEdit(keep: boolean) {
    if (!editing) return
    const value = keep ? parseMark(editing.mark).value : editing.value.trim()
    if (!value) return
    const text = v.text.replace(editing.mark, value)
    setEditing(null); setCopied(null)
    if (keep) updateVersion({ text }); else rescore(text)
  }

  function copy(force = false) {
    if (left.length && !force) { setCopied('warn'); return }
    navigator.clipboard.writeText(fill(v.text)); setCopied('ok')
  }

  const changed = focus.length > 0 && (focus.length !== (s.focus ?? []).length || focus.some((f) => !(s.focus ?? []).includes(f)))

  return (
    <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_25rem] lg:gap-20">
      {/* Left: the message and everything that changes it */}
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-lg">
          <span className="text-fg">Your draft</span>
          <b className={lb(s.judge.label).tone}>{lb(s.judge.label).text}</b>
          <ArrowRight className="size-5 text-fg" />
          <span className="text-fg">This version</span>
          <b className={lb(v.judge.label).tone}>{lb(v.judge.label).text}</b>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
          <span className="rounded-full bg-navy px-3 py-1 font-semibold text-white">{s.type === 'task_instruction' ? 'Task instruction' : 'Performance feedback'}</span>
          {s.team_focus && <span className="rounded-full px-3 py-1 font-medium text-fg ring-1 ring-navy/20">Team focus: {s.team_focus.area}</span>}
          <button onClick={() => restart({ type: otherType })} className="text-ink underline underline-offset-4 hover:text-brand-accent">
            Not right? Treat it as {otherType === 'task_instruction' ? 'a task instruction' : 'performance feedback'}
          </button>
        </div>

        <div className="mt-6 inline-flex rounded-full p-1 ring-1 ring-navy/20">
          {s.versions.map((x, i) => (
            <button key={i} onClick={() => { set({ ...s, current: i }); setEditing(null); setCopied(null) }}
              className={cn('rounded-full px-4 py-1.5 text-sm font-medium transition-colors', i === s.current ? 'bg-navy text-white' : 'text-fg hover:text-brand-accent')}>
              Version {String.fromCharCode(65 + i)} · {x.title.split(',')[0]}
            </button>
          ))}
        </div>

        <blockquote className="mt-6 border-l-2 border-brand-accent pl-6 text-xl leading-relaxed whitespace-pre-wrap text-fg">
          {v.text.split(MARK).map((p, i) => {
            if (!p.startsWith('[[')) return <span key={i}>{p}</span>
            const m = parseMark(p)
            return <button key={i} onClick={() => setEditing({ mark: p, value: m.value })} title={`Suggested ${m.label}. Tap to confirm or change.`}
              className="cursor-pointer rounded bg-brand-gold/25 px-1 text-fg underline decoration-brand-gold decoration-2 underline-offset-4 hover:bg-brand-gold/40">{m.value}</button>
          })}
        </blockquote>
        {left.length > 0 && !editing && <p className="mt-3 pl-6 text-sm text-note">Highlighted details are suggestions. Tap one to confirm or change it.</p>}
        {editing && (
          <div className="mt-4 flex flex-wrap items-end gap-3 border-l-2 border-brand-gold pl-6">
            <label className="flex-1">
              <span className="text-xs font-semibold tracking-[0.16em] text-fg uppercase">{parseMark(editing.mark).label}</span>
              <input autoFocus value={editing.value} onChange={(e) => setEditing({ ...editing, value: e.target.value })} onKeyDown={(e) => { if (e.key === 'Enter') saveEdit(false) }}
                className="mt-1 w-full border-0 border-b border-navy/30 bg-transparent py-1.5 text-[15px] text-fg outline-none focus:border-brand-accent" />
            </label>
            <button onClick={() => saveEdit(false)} className="rounded-full bg-navy px-4 py-2 text-sm font-medium text-white">Use this</button>
            <button onClick={() => saveEdit(true)} className="rounded-full px-4 py-2 text-sm font-medium text-fg ring-1 ring-navy/25">Keep suggestion</button>
          </div>
        )}

        {s.askNew && (
          <div className="mt-6 flex flex-wrap items-center gap-3 text-[15px] text-fg">
            <span>Is this task new to {s.reader ?? 'them'}?</span>
            <button onClick={() => restart({ type: s.type, newTask: true })} className="rounded-full bg-navy px-4 py-1.5 text-sm font-medium text-white">Yes, add how-to help</button>
            <button onClick={() => set({ ...s, askNew: false })} className="rounded-full px-4 py-1.5 text-sm font-medium text-fg ring-1 ring-navy/25">No</button>
          </div>
        )}

        <div className="mt-8 flex flex-wrap items-center gap-3">
          <button onClick={() => copy()} className="inline-flex items-center gap-2 rounded-full bg-brand-accent px-6 py-3 font-medium text-white hover:bg-brand-accent/90">
            {copied === 'ok' ? <Check className="size-4" /> : <Copy className="size-4" />}{copied === 'ok' ? 'Copied' : 'Copy message'}
          </button>
          {['Shorter', 'Friendlier', 'More formal'].map((q) => (
            <button key={q} onClick={() => ask(`Make it ${q.toLowerCase()}.`)} disabled={!!busy}
              className="rounded-full px-5 py-3 text-sm font-medium text-fg ring-1 ring-navy/25 hover:ring-navy/50 disabled:opacity-50">{q}</button>
          ))}
          <button onClick={reset} className="ml-auto inline-flex items-center gap-1.5 text-[15px] font-medium text-fg underline-offset-4 hover:underline"><RotateCcw className="size-4" /> Start over</button>
        </div>
        {busy && <p className="mt-3 flex items-center gap-2 text-sm text-fg"><Loader2 className="size-4 animate-spin text-brand-accent" />{busy}</p>}
        {copied === 'warn' && (
          <p className="mt-3 text-sm text-note">
            {left.length} suggested detail{left.length > 1 ? 's are' : ' is'} not confirmed: {left.map((m) => `${m.value} (${m.label})`).join(', ')}.{' '}
            <button onClick={() => copy(true)} className="font-medium text-fg underline underline-offset-4">Copy anyway</button>
          </p>
        )}
        {error && <p className="mt-3 text-brand-red">{error}</p>}

        {/* The coach is always here, not behind a button */}
        <div className="mt-10 rounded-3xl bg-white p-6 shadow-sm ring-1 ring-navy/10">
          <h3 className="flex items-center gap-3 text-xl font-semibold tracking-tight text-brand-accent"><span className="h-6 w-1 rounded-full bg-brand-accent" /><MessageSquare className="size-5" /> Talk to the coach</h3>
          <p className="mt-1 text-sm text-ink">Every change is scored again.</p>
          <Chat history={s.history} busy={busy} onSend={ask} />
        </div>
      </div>

      {/* Right: the scores, always visible, with the choice of what to improve built in */}
      <aside className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-navy/10 lg:sticky lg:top-28 lg:self-start">
        <ScorePanel draft={s.judge} v={v} focus={focus} setFocus={setFocus} />
        {changed && (
          <button onClick={rewrite} disabled={!!busy}
            className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-full bg-navy px-6 py-3 text-sm font-medium text-white hover:bg-navy/90 disabled:opacity-60">
            <SlidersHorizontal className="size-4" /> Rewrite both versions with these
          </button>
        )}
        <WhatChanged v={v} />
      </aside>
    </div>
  )
}

function Chat({ history, busy, onSend }: { history: Turn[]; busy: string | null; onSend: (m: string) => void }) {
  const [input, setInput] = useState('')
  return (
    <div className="mt-3">
      <div className="space-y-3">
        {history.map((t, i) => t.role === 'user'
          ? <p key={i} className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-navy px-4 py-2.5 text-[15px] text-white">{t.content}</p>
          : <p key={i} className="max-w-[90%] text-[15px] text-fg">{t.content}</p>)}
      </div>
      <form onSubmit={(e) => { e.preventDefault(); if (input.trim()) { onSend(input.trim()); setInput('') } }}
        className="mt-4 flex items-center gap-2 rounded-full px-4 ring-1 ring-navy/25 focus-within:ring-2 focus-within:ring-brand-accent/50">
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask for a change, give a missing detail, or ask why something scored low" maxLength={1500}
          className="flex-1 bg-transparent py-3 text-[15px] text-fg outline-none placeholder:text-hint" />
        <button type="submit" disabled={!!busy || !input.trim()} aria-label="Send" className="text-brand-accent disabled:text-hint"><Send className="size-5" /></button>
      </form>
    </div>
  )
}

/** Before scoring: what Message Coach checks, so the right-hand side explains the tool instead of standing empty. */
function WhatGetsChecked() {
  const lists: [string, string[]][] = [
    ['A good task instruction', ['Says what the finished work looks like', 'Gives a deadline', 'Explains why the work matters', 'Explains how to do it, if the task is new', 'Says when progress will be checked']],
    ['Good performance feedback', ['Comments on the work, not the person', 'Says exactly what to keep or change', 'Compares the work with a goal or standard', 'Gives a clear next step', 'Avoids discouraging wording']],
  ]
  return (
    <aside className="border-t border-navy/10 pt-8 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-10">
      <div className="text-xs font-semibold tracking-[0.16em] text-fg uppercase">What gets checked</div>
      {lists.map(([t, items]) => (
        <div key={t} className="mt-5">
          <div className="font-semibold text-fg">{t}</div>
          <ul className="mt-2 space-y-1.5">{items.map((x) => <li key={x} className="flex gap-3 text-[15px] text-fg"><span className="mt-2.5 h-px w-3 shrink-0 bg-brand-accent" />{x}</li>)}</ul>
        </div>
      ))}
      <p className="mt-6 text-sm text-ink">Each part is scored 1 to 5 against workplace research. You get two improved versions and can refine either.</p>
    </aside>
  )
}

/** The scores, always visible: each part by name with the draft and this version side by side. The tick on each row
 *  is the choice of what the versions should improve, so choosing happens where the scores are (H1 row 19). */
function ScorePanel({ draft, v, focus, setFocus }: { draft: Judge; v: Version; focus: string[]; setFocus: (f: string[]) => void }) {
  const [openKey, setOpenKey] = useState<string | null>(null)
  return (
    <div>
      <h3 className="flex items-center gap-3 text-xl font-semibold tracking-tight text-brand-accent"><span className="h-6 w-1 rounded-full bg-brand-accent" />How it scores</h3>
      <div className="mt-2 flex items-center gap-4 text-xs text-fg">
        <span className="inline-flex items-center gap-1.5"><span className="h-2 w-5 rounded-full bg-navy/30" /> Your draft</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2 w-5 rounded-full bg-brand-green" /> This version</span>
      </div>
      <ul className="mt-4 divide-y divide-navy/10 border-y border-navy/10">
        {Object.entries(draft.dimensions).map(([k, d]) => {
          const on = focus.includes(k)
          const after = v.judge.dimensions[k]
          return (
            <li key={k} className="py-3.5">
              <div className="flex items-start justify-between gap-3">
                <button onClick={() => setOpenKey(openKey === k ? null : k)} aria-expanded={openKey === k} title="Show what the judge said"
                  className="inline-flex items-center gap-1 text-left font-medium text-fg hover:text-brand-accent">
                  {dimName(k)}<ChevronDown className={cn('size-3.5 transition-transform', openKey === k && 'rotate-180')} />
                </button>
                <label className="flex shrink-0 cursor-pointer items-center gap-1.5 text-xs font-medium text-fg" title="Tick to have the versions work on this part">
                  <input type="checkbox" checked={on} onChange={() => setFocus(on ? focus.filter((f) => f !== k) : [...focus, k])} className="size-4 accent-[#17233B]" />
                  Improve
                </label>
              </div>
              <div className="mt-2 grid grid-cols-[4.5rem_1fr] items-center gap-y-1 text-xs text-fg">
                <span>Draft</span><Bars dim={d} faded />
                <span>Version</span><Bars dim={after} />
              </div>
              {openKey === k && after?.note && <p className="mt-2 text-sm leading-snug text-ink">{after.note}</p>}
            </li>
          )
        })}
      </ul>
      <p className="mt-3 text-xs text-ink">Click a part to see why it scored that way. Ticked parts are what the versions work on; low scores are ticked for you.</p>
    </div>
  )
}

/** What the version changed and the research behind it, one click away under the scores. */
function WhatChanged({ v }: { v: Version }) {
  const cites = [...new Set(v.changes.flatMap((c) => c.card_ids.map((id) => v.cards[id]).filter(Boolean)))]
  if (!v.changes.length && !v.warnings.length) return null
  return (
    <details className="mt-6 group">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 text-sm font-medium text-fg hover:text-brand-accent">
        <ChevronDown className="size-4 transition-transform group-open:rotate-180" /> What changed, and the research behind it
      </summary>
      <ul className="mt-3 space-y-2">{v.changes.map((c, i) => <li key={i} className="text-sm text-fg"><b>{dimName(c.dimension)}.</b> {c.what} <span className="text-ink">{c.why}</span></li>)}</ul>
      {cites.length > 0 && <p className="mt-3 text-xs text-ink">Research: {cites.join('; ')}</p>}
      {v.warnings.map((w) => <p key={w} className="mt-3 text-sm text-note">{w}</p>)}
    </details>
  )
}

function Bars({ dim, faded }: { dim: Dimension | undefined; faded?: boolean }) {
  const value = dim?.score
  if (value === null || value === undefined) return <span className="text-sm text-ink">Not applicable</span>
  const tone = value >= 4 ? 'bg-brand-green' : value === 3 ? 'bg-brand-gold' : 'bg-brand-red'
  return (
    <span className={cn('inline-flex items-center gap-3', faded && 'opacity-45')}>
      <span className="flex gap-1">{[1, 2, 3, 4, 5].map((i) => <span key={i} className={cn('h-2 w-5 rounded-full', i <= value ? tone : 'bg-navy/10')} />)}</span>
      <span className="text-sm font-semibold tabular-nums text-fg">{value}</span>
    </span>
  )
}
