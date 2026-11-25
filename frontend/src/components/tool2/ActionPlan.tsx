import { ArrowRight, ChevronDown, CheckCircle2, Circle, ClipboardList, Download, ExternalLink, Loader2, MessageSquareText, RefreshCw, Trash2 } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'

import { useDataset } from '@/lib/dataset'
import { AREA_TYPE, type TeamFocus } from '@/lib/teamFocus'
import { api, type Plan, type PlanArea, type PlanIdeas, type PlanRecord } from '@/lib/api'
import { cn } from '@/lib/utils'

/** Team action plan (DECISIONS.md H1 row 10). Prepare: a meeting guide built on Gallup's State of the Team outline.
 *  Record: what the team decided. The record stays in this browser and is only sent to the server to build a PDF.
 *  Layout follows the focus areas list: open rows divided by hairlines, large numerals, no boxes or grey fills. */

const EMPTY: PlanRecord = { goal: '', item: '', actions: Array.from({ length: 4 }, () => ({ action: '', owner: '', date: '' })), checkin: '' }
const key = (teamId: string) => `commsalign-plan-${teamId}`

function load(teamId: string): PlanRecord {
  try {
    const raw = localStorage.getItem(key(teamId))
    return raw ? { ...EMPTY, ...JSON.parse(raw) } : EMPTY
  } catch { return EMPTY }
}

export function ActionPlan({ teamId }: { teamId: string }) {
  const [open, setOpen] = useState(false)
  const [plan, setPlan] = useState<Plan | null>(null)
  const [ideas, setIdeas] = useState<PlanIdeas | null>(null)
  const [ideasBusy, setIdeasBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<'prepare' | 'record'>('prepare')
  const [record, setRecord] = useState<PlanRecord>(() => load(teamId))
  const [pdfBusy, setPdfBusy] = useState(false)
  const navigate = useNavigate()
  const ds = useDataset()?.id ?? ''

  useEffect(() => { try { localStorage.setItem(key(teamId), JSON.stringify(record)) } catch { /* storage blocked */ } }, [teamId, record])

  async function getIdeas(regenerate = false) {
    setIdeasBusy(true)
    try { setIdeas(await api.planIdeas(teamId, regenerate, ds)) } catch (e) { setError((e as Error).message) } finally { setIdeasBusy(false) }
  }

  async function create() {
    setOpen(true)
    setError(null)
    try {
      const p = await api.plan(teamId, ds)
      setPlan(p)
      if (!p.hidden && p.candidates.length) getIdeas()
    } catch (e) { setError((e as Error).message) }
  }

  async function pdf() {
    if (!plan) return
    setPdfBusy(true)
    try {
      const blob = await api.planPdf(teamId, ideas, record, ds)
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = `CommsAlign action plan - ${plan.team}.pdf`
      a.click()
      setTimeout(() => URL.revokeObjectURL(a.href), 2000)
    } catch (e) { setError((e as Error).message) } finally { setPdfBusy(false) }
  }

  function invite() {
    const draft = 'Hi all, I would like us to look at our latest survey results together and agree on what to work on next. '
      + 'Can you join a team conversation on [day and time?] in [place or link?]? We will pick one team goal, choose one area to focus on, '
      + 'and agree on three to four actions and who owns them. Please come with one thing that helps you do good work here and one thing '
      + 'that gets in the way. No one will be asked about their own survey answers.'
    navigate('/message-coach', { state: { draft, type: 'task_instruction' } })
  }

  if (!open) {
    return (
      <div className="flex flex-wrap items-center gap-5 border-y border-navy/10 py-7">
        <span className="flex size-11 items-center justify-center rounded-full bg-navy text-brand-gold"><ClipboardList className="size-5" /></span>
        <p className="flex-1 text-lg text-fg">Prepare the team conversation, then record what the team decides.</p>
        <button onClick={create} className="rounded-full bg-navy px-6 py-3 text-sm font-medium text-white hover:bg-navy/90">Create action plan</button>
      </div>
    )
  }
  if (error && !plan) return <p className="text-brand-red">{error}</p>
  if (!plan) return <p className="flex items-center gap-2 text-fg"><Loader2 className="size-4 animate-spin" /> Building the plan…</p>
  if (plan.hidden) return <p className="text-fg">{plan.note}</p>

  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-8 gap-y-4 border-b border-navy/10">
        <div className="flex gap-7">
          {(['prepare', 'record'] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)}
              className={cn('relative pb-3 text-[15px] text-fg transition-colors', tab === t ? 'font-semibold' : 'font-normal hover:text-brand-accent')}>
              {t === 'prepare' ? 'Prepare the conversation' : 'Record what the team decided'}
              {tab === t && <span className="absolute -bottom-px left-0 h-0.5 w-full bg-brand-accent" />}
            </button>
          ))}
        </div>
        <div className="mb-3 ml-auto flex flex-wrap gap-2">
          <button onClick={invite} className="inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium text-fg ring-1 ring-navy/20 hover:ring-navy/40">
            <MessageSquareText className="size-4" /> Draft the invite in Message Coach
          </button>
          <button onClick={pdf} className="inline-flex items-center gap-2 rounded-full bg-brand-accent px-4 py-2 text-sm font-medium text-white hover:bg-brand-accent/90">
            {pdfBusy ? <Loader2 className="size-4 animate-spin" /> : <Download className="size-4" />} Download plan (PDF)
          </button>
        </div>
      </div>
      {error && <p className="mt-4 text-sm text-brand-red">{error}</p>}
      <div className="pt-8">
        {tab === 'prepare' ? <Prepare plan={plan} ideas={ideas} busy={ideasBusy} regenerate={() => getIdeas(true)} />
          : <Record plan={plan} record={record} setRecord={setRecord} clear={() => setRecord(EMPTY)} />}
      </div>
    </div>
  )
}

const TAGS = {
  data: ['Survey data', 'text-fg'],
  research: ['Team research', 'text-brand-accent'],
  gallup: ['Gallup', 'text-fg'],
  model: ['Model suggestion', 'text-[#9a6c0e]'],
  judgment: ['Team judgment', 'text-fg'],
} as const

/** Where a line comes from, as a small coloured label. Every part of the plan carries one. */
function Tag({ kind }: { kind: keyof typeof TAGS }) {
  const [label, tone] = TAGS[kind]
  return <span className={cn('text-[11px] font-semibold tracking-[0.14em] uppercase', tone)}>{label}</span>
}

function Label({ children, tag }: { children: ReactNode; tag?: keyof typeof TAGS }) {
  return (
    <div className="flex flex-wrap items-baseline gap-x-3">
      <span className="text-xs font-semibold tracking-[0.16em] text-fg uppercase">{children}</span>
      {tag && <Tag kind={tag} />}
    </div>
  )
}

function Dash({ children }: { children: ReactNode }) {
  return <li className="flex gap-3 text-[15px] leading-snug text-fg"><span className="mt-2.5 h-px w-4 shrink-0 bg-brand-accent" />{children}</li>
}

function Status({ c }: { c: PlanArea }) {
  return (
    <span className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
      {c.status && (
        <span className={cn('inline-flex items-center gap-2 font-medium', c.status === 'Clear gap' ? 'text-brand-red' : 'text-[#9a6c0e]')}>
          <span className={cn('size-2 rounded-full', c.status === 'Clear gap' ? 'bg-brand-red' : 'bg-brand-gold')} />{c.status}
        </span>
      )}
      {c.check_first && <span className="text-fg">Check with the team first</span>}
      {c.close_to_4 && <span className="text-fg">Close to 4</span>}
    </span>
  )
}

/** A section that shows one line until opened. Used so the plan reads as a short outline (H1 row 20). */
function Fold({ title, meta, open, onToggle, children, big }: { title: ReactNode; meta?: ReactNode; open: boolean; onToggle: () => void; children: ReactNode; big?: boolean }) {
  return (
    <div>
      <button onClick={onToggle} aria-expanded={open} className="group flex w-full items-center gap-4 py-4 text-left">
        <div className="min-w-0 flex-1">
          <div className={cn('font-semibold tracking-tight text-fg group-hover:text-brand-accent', big ? 'text-xl' : 'text-[15px]')}>{title}</div>
          {meta && <div className="mt-0.5 text-sm text-ink">{meta}</div>}
        </div>
        <ChevronDown className={cn('size-5 shrink-0 text-fg transition-transform', open && 'rotate-180')} />
      </button>
      {open && <div className="pb-6">{children}</div>}
    </div>
  )
}

function Prepare({ plan, ideas, busy, regenerate }: { plan: Plan; ideas: PlanIdeas | null; busy: boolean; regenerate: () => void }) {
  const [checked, setChecked] = useState<boolean[]>(plan.five_signs.signs.map(() => false))
  const [openStep, setOpenStep] = useState<number | null>(plan.candidates.length ? 3 : 1)
  const [after, setAfter] = useState<'follow' | 'signs' | null>(null)
  return (
    <div className="space-y-12">
      {/* Before the meeting: one compact line per area */}
      <section>
        <Label>Before the meeting</Label>
        <p className="mt-2 max-w-3xl text-sm text-fg">{plan.notes.choice}</p>
        {plan.candidates.length === 0 && <p className="mt-4 text-fg">No area is flagged for this team. Use Gallup's steps to choose an item together, and protect the strength below.</p>}
        {plan.candidates.length > 0 && (
          <table className="mt-5 w-full text-left">
            <thead>
              <tr className="border-b border-navy/15 text-xs font-semibold tracking-[0.12em] text-ink uppercase">
                <th className="pb-2 font-semibold">Area</th>
                <th className="pb-2 font-semibold">Result</th>
                <th className="pb-2 text-right font-semibold">Team</th>
                <th className="pb-2 text-right font-semibold">Company</th>
                <th className="pb-2 text-right font-semibold">Gap</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy/10">
              {plan.candidates.map((c) => (
                <tr key={c.area_id}>
                  <td className="py-3 font-medium text-fg">{c.area}</td>
                  <td className="py-3"><Status c={c} /></td>
                  <td className="py-3 text-right tabular-nums text-fg">{c.mean.toFixed(2)}</td>
                  <td className="py-3 text-right tabular-nums text-fg">{c.company.toFixed(2)}</td>
                  <td className="py-3 text-right font-semibold tabular-nums text-brand-red">{c.diff.toFixed(2)}</td>
                </tr>
              ))}
              <tr>
                <td className="py-3 font-medium text-fg">{plan.strength.area}</td>
                <td className="py-3 text-sm"><span className="inline-flex items-center gap-2 font-medium text-brand-green"><span className="size-2 rounded-full bg-brand-green" />{plan.strength.above_company ? 'Strength to protect' : 'Highest other area'}</span></td>
                <td className="py-3 text-right tabular-nums text-fg">{plan.strength.mean.toFixed(2)}</td>
                <td className="py-3 text-right tabular-nums text-fg">{plan.strength.company.toFixed(2)}</td>
                <td className={cn('py-3 text-right font-semibold tabular-nums', plan.strength.above_company ? 'text-brand-green' : 'text-fg')}>{plan.strength.diff >= 0 ? '+' : ''}{plan.strength.diff.toFixed(2)}</td>
              </tr>
            </tbody>
          </table>
        )}
        <p className="mt-4 text-sm text-fg"><b>Keep in mind.</b> {plan.notes.anonymity.replace(/\s*\(Team judgment.*\)$/, '')} {plan.notes.comparison}</p>
      </section>

      {/* Gallup's four steps as an outline; one open at a time */}
      <section>
        <Label>The team conversation, in four steps</Label>
        <ol className="mt-2 divide-y divide-navy/10 border-y border-navy/10">
          {plan.steps.map((s) => (
            <li key={s.n}>
              <Fold big open={openStep === s.n} onToggle={() => setOpenStep(openStep === s.n ? null : s.n)}
                title={<span><span className="mr-3 font-light tabular-nums text-ink">{String(s.n).padStart(2, '0')}</span>{s.title}</span>}
                meta={s.n === 3 && plan.candidates.length ? `${s.questions.length} questions, then ${plan.candidates.length} areas with habits and starter ideas` : `${s.questions.length} questions`}>
                <p className="text-fg">{s.instruction}</p>
                <ul className="mt-3 space-y-2">{s.questions.map((q) => <Dash key={q}>{q}</Dash>)}</ul>
                <p className="mt-3 text-xs text-ink">{s.citation}</p>
                {s.n === 3 && plan.candidates.length > 0 && (
                  <Areas plan={plan} ideas={ideas} busy={busy} regenerate={regenerate} />
                )}
              </Fold>
            </li>
          ))}
        </ol>
      </section>

      {/* After the meeting: two folded lists */}
      <section>
        <Label>After the meeting</Label>
        <div className="mt-2 divide-y divide-navy/10 border-y border-navy/10">
          <Fold open={after === 'follow'} onToggle={() => setAfter(after === 'follow' ? null : 'follow')}
            title="Follow-up" meta={`${plan.follow_up.length + 1} points from Gallup on keeping the plan moving`}>
            <ul className="space-y-3">
              {plan.follow_up.map((f) => (
                <Dash key={f.text}>
                  <span>{f.text}{' '}
                    <span className="text-xs">{f.url ? <a href={f.url} target="_blank" rel="noreferrer" className="text-brand-accent hover:underline">{f.citation}<ExternalLink className="ml-0.5 inline size-3" /></a> : f.citation}</span>
                  </span>
                </Dash>
              ))}
              <Dash>Then look at the same items at the next survey round. Gallup's advice is to focus on how the team works rather than the score, and a change in scores does not by itself show what caused it.</Dash>
            </ul>
          </Fold>
          <Fold open={after === 'signs'} onToggle={() => setAfter(after === 'signs' ? null : 'signs')}
            title="Five signs of an effective conversation" meta={`A checklist to tick during the meeting${checked.some(Boolean) ? `, ${checked.filter(Boolean).length} of 5 ticked` : ''}`}>
            <ul className="space-y-3">
              {plan.five_signs.signs.map((x, i) => (
                <li key={x}>
                  <button onClick={() => setChecked(checked.map((v, j) => (j === i ? !v : v)))} className="flex gap-3 text-left text-[15px] leading-snug text-fg">
                    {checked[i] ? <CheckCircle2 className="size-5 shrink-0 text-brand-accent" /> : <Circle className="size-5 shrink-0 text-hint" />}{x}
                  </button>
                </li>
              ))}
            </ul>
            <p className="mt-3 text-xs text-ink">{plan.five_signs.citation}</p>
          </Fold>
        </div>
      </section>
    </div>
  )
}

/** Step 3's areas, one at a time behind a small switch instead of stacked. */
function Areas({ plan, ideas, busy, regenerate }: { plan: Plan; ideas: PlanIdeas | null; busy: boolean; regenerate: () => void }) {
  const [current, setCurrent] = useState(0)
  const c = plan.candidates[Math.min(current, plan.candidates.length - 1)]
  return (
    <div className="mt-8">
      <div className="flex flex-wrap items-center gap-3">
        <div className="inline-flex flex-wrap rounded-full p-1 ring-1 ring-navy/20" role="tablist" aria-label="Candidate areas">
          {plan.candidates.map((x, i) => (
            <button key={x.area_id} role="tab" aria-selected={x.area_id === c.area_id} onClick={() => setCurrent(i)}
              className={cn('rounded-full px-4 py-1.5 text-sm font-medium transition-colors', x.area_id === c.area_id ? 'bg-navy text-white' : 'text-fg hover:text-brand-accent')}>
              {x.area}
            </button>
          ))}
        </div>
        {ideas && (
          <button onClick={regenerate} disabled={busy} className="ml-auto inline-flex items-center gap-1.5 text-sm font-medium text-fg hover:text-brand-accent disabled:opacity-50">
            <RefreshCw className={cn('size-3.5', busy && 'animate-spin')} /> Suggest different starter ideas
          </button>
        )}
      </div>
      <AreaBlock key={c.area_id} c={c} team={plan.team} ideas={ideas?.areas[c.area_id]} cites={ideas?.citations ?? {}} busy={busy} />
    </div>
  )
}

/** "Detert & Burris (2007), Study 1 results p.873" becomes "Detert & Burris (2007)"; the full reference stays on hover. */
function shortSources(list: string[]) {
  return [...new Set(list.map((c) => c.replace(/^(Gallup), ([^,]+),.*$/, '$1, $2').replace(/^(.+?\(\d{4}\)).*$/, '$1')))].join('; ')
}

function AreaBlock({ c, team, ideas, cites, busy }: { c: PlanArea; team: string; ideas?: { text: string; habit: string; citations: string[] }[]; cites: Record<string, string>; busy: boolean }) {
  const navigate = useNavigate()
  const [more, setMore] = useState<'gallup' | 'limits' | null>(null)
  // The one link from Team Diagnostic to Message Coach (H1 row 18): optional, and nothing is sent until the manager asks.
  const practise = () => navigate('/message-coach', {
    state: { teamFocus: { team, area: c.area, area_id: c.area_id, habits: c.habits } satisfies TeamFocus, type: AREA_TYPE[c.area_id] },
  })
  return (
    <div className="mt-6 border-l-2 border-brand-accent pl-6">
      <div className="grid gap-8 md:grid-cols-2">
        <div className="space-y-5">
          <div>
            <Label>What to practise</Label>
            <ul className="mt-2 space-y-2">{c.habits.map((h) => <Dash key={h}>{h}</Dash>)}</ul>
            <button onClick={practise} className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-brand-accent hover:underline">
              Practise this in a message <ArrowRight className="size-3.5" />
            </button>
          </div>
          <div>
            <Label>Ask the team</Label>
            <p className="mt-2 text-[15px] text-fg italic">“{c.our_question}”</p>
          </div>
        </div>
        <div>
          <Label>Starter ideas from AI, for the team to react to</Label>
          {!ideas && busy && <p className="mt-3 flex items-center gap-2 text-sm text-fg"><Loader2 className="size-4 animate-spin" /> Drafting ideas from the research…</p>}
          {ideas && ideas.length === 0 && <p className="mt-3 text-sm text-fg">No idea passed the checks. Try “Suggest different starter ideas”.</p>}
          <ol className="mt-2 space-y-3">
            {ideas?.map((i, n) => (
              <li key={i.text} className="flex gap-3">
                <span className="font-light tabular-nums text-[#9a6c0e]">{String.fromCharCode(97 + n)}</span>
                <div title={`Habit: ${i.habit}. Sources: ${i.citations.map((x) => cites[x] ?? x).join('; ')}`}>
                  <p className="text-[15px] text-fg">{i.text}</p>
                  <p className="mt-0.5 text-xs text-ink">{shortSources(i.citations.map((x) => cites[x] ?? x))}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
      <div className="mt-5 flex flex-wrap gap-x-5 gap-y-2 text-sm">
        <button onClick={() => setMore(more === 'gallup' ? null : 'gallup')} aria-expanded={more === 'gallup'} className="inline-flex items-center gap-1 font-medium text-fg hover:text-brand-accent">
          <ChevronDown className={cn('size-4 transition-transform', more === 'gallup' && 'rotate-180')} /> Gallup's questions for this area ({c.gallup_questions.length})
        </button>
        {c.findings.length > 0 && (
          <button onClick={() => setMore(more === 'limits' ? null : 'limits')} aria-expanded={more === 'limits'} className="inline-flex items-center gap-1 font-medium text-fg hover:text-brand-accent">
            <ChevronDown className={cn('size-4 transition-transform', more === 'limits' && 'rotate-180')} /> Limits of the research
          </button>
        )}
      </div>
      {more === 'gallup' && (
        <div className="mt-3">
          <ul className="space-y-2">{c.gallup_questions.map((q) => <Dash key={q}>{q}</Dash>)}</ul>
          <p className="mt-2 text-xs text-ink">Gallup, State of the Team Conversation Outline, p. 2</p>
        </div>
      )}
      {more === 'limits' && <p className="mt-3 text-sm leading-relaxed text-fg">{c.findings.slice(0, 2).map((f) => f.limits).join(' ')}</p>}
    </div>
  )
}

function Record({ plan, record, setRecord, clear }: { plan: Plan; record: PlanRecord; setRecord: (r: PlanRecord) => void; clear: () => void }) {
  const set = (patch: Partial<PlanRecord>) => setRecord({ ...record, ...patch })
  const field = 'w-full border-0 border-b border-navy/20 bg-transparent px-0 py-2 text-[15px] text-fg outline-none placeholder:text-hint focus:border-brand-accent'
  const label = 'text-xs font-semibold tracking-[0.16em] text-fg uppercase'
  return (
    <div className="max-w-4xl space-y-9">
      <p className="text-fg">Fill this in during or after the conversation. It is saved in this browser only and is sent to the server just to build the PDF.</p>
      <label className="block">
        <span className={label}>Team performance goal</span>
        <textarea rows={2} value={record.goal} onChange={(e) => set({ goal: e.target.value })} className={cn(field, 'mt-1 resize-none')} placeholder="What the team agreed matters most right now" />
      </label>
      <label className="block">
        <span className={label}>Item the team chose</span>
        <select value={record.item} onChange={(e) => set({ item: e.target.value })} className={cn(field, 'mt-1')}>
          <option value="">Choose…</option>
          {plan.all_areas.map((a) => <option key={a.area_id} value={a.area}>{a.area} ({a.mean.toFixed(2)})</option>)}
        </select>
        <span className="mt-2 block text-xs text-fg">Gallup's outline picks one item. The team may add a second or third later.</span>
      </label>
      <div>
        <span className={label}>Actions, three to four</span>
        <ol className="mt-2">
          {record.actions.map((a, i) => (
            <li key={i} className="grid items-end gap-x-6 md:grid-cols-[2rem_1fr_12rem_9rem]">
              <span className="pb-2 text-lg font-light tabular-nums text-fg">{i + 1}</span>
              {(['action', 'owner', 'date'] as const).map((k) => (
                <input key={k} value={a[k]} placeholder={k === 'action' ? 'Action' : k === 'owner' ? 'Owner, from the team' : 'By when'}
                  onChange={(e) => set({ actions: record.actions.map((x, j) => (j === i ? { ...x, [k]: e.target.value } : x)) })} className={field} />
              ))}
            </li>
          ))}
        </ol>
      </div>
      <label className="block">
        <span className={label}>Check-in rhythm</span>
        <input value={record.checkin} onChange={(e) => set({ checkin: e.target.value })} className={cn(field, 'mt-1')}
          placeholder="When the team will ask: did we do it, and did it make a difference?" />
      </label>
      <button onClick={clear} className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-red hover:underline"><Trash2 className="size-4" /> Clear this plan</button>
    </div>
  )
}
