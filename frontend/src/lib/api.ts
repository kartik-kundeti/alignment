// Typed calls to the FastAPI backend (backend/main.py). In development Vite forwards /api to port 8000.

export type Evidence = { finding: string; source: string }

export type Q12Item = { id: string; text: string | null; source: string }
export type AreaResult = {
  q12?: Q12Item
  item_id: string
  label: string
  name: string
  mean: number
  company: number
  gap: number
  interval: [number, number] | null
  status: 'Clear gap' | 'Possible gap' | string
  is_theme: boolean
  rank: number | null
  practice: string[]
  question: string
  strength: string
  evidence: Evidence[]
  teams?: { id: string; name: string; status: string }[]
}

export type Cell = { mean: number; diff: number; theme: string | null }

export type GroupResult = {
  id: string
  name: string
  kind: 'team' | 'department'
  respondents: number
  suppressed: boolean
  department?: string
  themes: AreaResult[]
  areas: AreaResult[]
  team_list?: { id: string; name: string; respondents: number; suppressed: boolean; themes: string[]; cells: Record<string, Cell> }[]
}

export type Overview = {
  rules: { floor: number; minimum: number; top_n: number }
  areas: { item_id: string; label: string; name: string; strength: string; checklist_score: number }[]
  departments: { id: string; name: string; teams: string[]; respondents: number; theme_count: number }[]
  teams: { id: string; name: string; department: string; respondents: number; suppressed: boolean; theme_count: number }[]
}

export type Company = {
  reported: number
  suppressed: number
  focus: string[]
  areas: { item_id: string; label: string; q12?: Q12Item; teams_clear: string[]; teams_possible: string[]; practice: string[]; question: string; evidence: Evidence[] }[]
  heatmap: { team: string; team_id: string; department: string; cells: Record<string, Cell> }[]
  departments: { name: string; respondents: number; themes: string[]; cells: Record<string, Cell> }[]
  scorecard: { item_id: string; label: string; company: number; low: number; low_team: string; high: number; high_team: string; below_floor: number; teams: number }[]
}

export type Tool1Rubric = {
  message_type: string
  label: string
  dimensions: { code: string; name: string; definition: string; sources: string[] }[]
  context: { finding: string; source: string }[]
}

export type Research = {
  tool1: Tool1Rubric[]
  checks: Record<string, string>
  label_rule: string
  areas: { item_id: string; label: string; strength: string; score: number; in_scope: boolean; checks: Record<string, { pass: boolean; why: string }> }[]
  sources: { citation: string; tools: string[] }[]
}

export type Dimension = { status: string; evidence: string | string[]; note: string; score: number | null }
export type Judge = {
  message_type: string
  in_scope: boolean
  abstain: boolean
  abstain_reason: string | null
  dimensions: Record<string, Dimension>
  label: string | null
  confidence_level: string
  confidence_note: string
  warnings: string[]
}
export type Change = { dimension: string; what: string; why: string; card_ids: string[] }
export type Card = { id: string; dimension: string; finding: string; limits: string; setting: string; source: string; locator: string }
export type Rewrite = { rewrite: string; changes: Change[]; targeted: string[]; cards: Card[]; placeholders: string[]; warnings: string[] }
export type Review = { before: Judge; rewrite: Rewrite | null; after: Judge | null }
export type Suggestion = { value: string; label: string }
export type Version = { title: string; focus: string[]; text: string; changes: Change[]; cards: Record<string, string>; warnings: string[]; suggestions: Suggestion[]; judge: Judge }
export type ChatTurn2 = { role: 'user' | 'assistant'; content: string }
export type RefineState = { message_type: string; text: string; judge: Judge; history: ChatTurn2[]; reply?: string; steps?: { action: string; summary: string; label?: string | null }[]; suggestions?: Suggestion[] }
export type StreamEvent = { type: 'working'; text: string } | { type: 'step'; step: unknown } | { type: 'result'; result: unknown } | { type: 'error'; message: string }

/** Reads a stream of JSON lines: calls onWorking for progress notices and resolves with the result. */
async function stream<T>(url: string, body: unknown, onWorking: (text: string) => void): Promise<T> {
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!res.ok || !res.body) {
    const err = await res.json().catch(() => ({}))
    throw new Error(err.detail ?? `Request failed (${res.status})`)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (value) buf += decoder.decode(value, { stream: true })
    let i: number
    while ((i = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, i).trim()
      buf = buf.slice(i + 1)
      if (!line) continue
      const e = JSON.parse(line) as StreamEvent
      if (e.type === 'error') throw new Error(e.message)
      if (e.type === 'working') onWorking(e.text)
      if (e.type === 'result') return e.result as T
    }
    if (done) break
  }
  throw new Error('The request ended without a result.')
}

export type StartResult = {
  type: 'task_instruction' | 'performance_feedback' | 'other'; reader: string | null; draft: string; note?: string
  judge?: Judge; focus?: string[]; new_task?: boolean; ask_new_task?: boolean; versions?: Version[]
}

export type CoachEvent =
  | { type: 'step'; step: CoachStep }
  | { type: 'working'; text: string }
  | { type: 'state'; state: CoachState }
  | { type: 'error'; message: string }
export type CoachQuestion = { placeholder: string; question: string }
export type CoachStep = { action: 'scored' | 'rewrite' | 'asked' | 'answered' | 'finished'; summary: string; label?: string | null }
export type CoachState = {
  draft: string; message_type: string; text: string; before: Judge | null; latest: Judge | null
  rewrites: number; asks: number; changes: Change[]; cards: Record<string, string>; warnings: string[]
  steps: CoachStep[]; questions: CoachQuestion[]; done: boolean; summary: string | null
}

export type AgentCitation = { id: string; citation: string; url: string | null; page: number | null; section: string | null; text: string }
export type AgentStep = { tool: string; input: Record<string, unknown>; summary: string }
export type AgentAnswer = { answer: string; citations: AgentCitation[]; general_guidance: boolean; steps: AgentStep[]; warnings: string[] }
export type PlanArea = {
  area_id: string; area: string; mean: number; company: number; diff: number; status: string | null
  check_first: boolean; close_to_4: boolean; evidence_strength: string | null; habits: string[]; our_question: string
  gallup_questions: string[]; findings: { id: string; citation: string; limits: string }[]
}
export type PlanStep = { n: number; title: string; instruction: string; questions: string[]; citation: string }
export type Plan = {
  team_id: string; team: string; department: string | null; hidden: boolean; note?: string; respondents?: number
  candidates: PlanArea[]
  strength: { area_id: string; area: string; mean: number; company: number; diff: number; above_company: boolean; label: string }
  all_areas: { area_id: string; area: string; mean: number }[]
  notes: Record<'comparison' | 'possible_gap' | 'close_to_4' | 'anonymity' | 'choice', string>
  steps: PlanStep[]
  five_signs: { signs: string[]; citation: string }
  follow_up: { text: string; id: string; citation: string; url: string | null }[]
  sources: Record<string, string>
}
export type PlanIdea = { text: string; habit: string; citations: string[] }
export type PlanIdeas = { areas: Record<string, PlanIdea[]>; dropped: string[]; citations: Record<string, string> }
export type PlanRecord = { goal: string; item: string; actions: { action: string; owner: string; date: string }[]; checkin: string }
export type ChatTurn = { role: 'user' | 'assistant'; content: string }

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(body.detail ?? `Request failed (${res.status})`)
  }
  return res.json() as Promise<T>
}

const q = (ds: string) => (ds ? `?dataset=${encodeURIComponent(ds)}` : '')

export const api = {
  // ds: an uploaded data set id, or empty for the simulated data (DECISIONS.md H1 row 12)
  overview: (ds = '') => request<Overview>(`/api/tool2/overview${q(ds)}`),
  team: (id: string, ds = '') => request<GroupResult>(`/api/tool2/team/${encodeURIComponent(id)}${q(ds)}`),
  department: (id: string, ds = '') => request<GroupResult>(`/api/tool2/department/${encodeURIComponent(id)}${q(ds)}`),
  company: (ds = '') => request<Company>(`/api/tool2/company${q(ds)}`),
  upload: async (file: File) => {
    const res = await fetch('/api/tool2/upload', { method: 'POST', headers: { 'Content-Type': 'text/csv', 'X-Filename': file.name.replace(/[^\x20-\x7e]/g, '') }, body: file })
    const body = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(body.detail ?? `Upload failed (${res.status})`)
    return body as { id: string; name: string; rows: number; teams: number; teams_shown: number; departments: number; warnings: string[] }
  },
  research: () => request<Research>('/api/research'),
  review: (draft: string, message_type: string) =>
    request<Review>('/api/tool1/review', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ draft, message_type }),
    }),
  plan: (teamId: string, ds = '') => request<Plan>(`/api/plan/team/${encodeURIComponent(teamId)}${q(ds)}`),
  planIdeas: (teamId: string, regenerate = false, ds = '') =>
    request<PlanIdeas>(`/api/plan/team/${encodeURIComponent(teamId)}/ideas`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ regenerate, dataset: ds }),
    }),
  planPdf: async (teamId: string, ideas: PlanIdeas | null, record: PlanRecord, ds = '') => {
    const res = await fetch(`/api/plan/team/${encodeURIComponent(teamId)}/pdf`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ideas: ideas ?? {}, record, dataset: ds }),
    })
    if (!res.ok) throw new Error(`Could not build the PDF (${res.status})`)
    return res.blob()
  },
  ask: (question: string, history: ChatTurn[], context?: string, ds = '') =>
    request<AgentAnswer>('/api/agent/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, history, context, dataset: ds }),
    }),
  coach: (draft: string, message_type: string) =>
    request<CoachState>('/api/tool1/coach', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ draft, message_type }),
    }),
  /** Live session: calls onEvent for each step or "working" notice as it happens, then resolves with the final state. */
  coachStream: async (body: { draft?: string; message_type?: string; state?: CoachState; answers?: Record<string, string> },
    onEvent: (e: CoachEvent) => void): Promise<CoachState> => {
    const res = await fetch('/api/tool1/coach/stream', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    if (!res.ok || !res.body) {
      const err = await res.json().catch(() => ({}))
      throw new Error(err.detail ?? `Request failed (${res.status})`)
    }
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buf = ''
    let final: CoachState | null = null
    for (;;) {
      const { done, value } = await reader.read()
      if (value) buf += decoder.decode(value, { stream: true })
      let i: number
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i).trim()
        buf = buf.slice(i + 1)
        if (!line) continue
        const e = JSON.parse(line) as CoachEvent
        if (e.type === 'error') throw new Error(e.message)
        if (e.type === 'state') final = e.state
        else onEvent(e)
      }
      if (done) break
    }
    if (!final) throw new Error('The session ended without a result.')
    return final
  },
  coachContinue: (state: CoachState, answers: Record<string, string>) =>
    request<CoachState>('/api/tool1/coach/continue', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ state, answers }),
    }),
  start: (body: { draft: string; message_type?: string; new_task?: boolean; team_focus?: { team: string; area: string; habits: string[] } | null }, onWorking: (t: string) => void) =>
    stream<StartResult>('/api/tool1/start', body, onWorking),
  score: (draft: string, message_type: string) =>
    request<{ judge: Judge; focus: string[] }>('/api/tool1/score', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ draft, message_type }),
    }),
  versions: (body: { draft: string; message_type: string; judge: Judge; focus: string[]; new_task: boolean; team_focus?: { team: string; area: string; habits: string[] } | null }, onWorking: (t: string) => void) =>
    stream<Version[]>('/api/tool1/versions', body, onWorking),
  refine: (state: RefineState, message: string, onWorking: (t: string) => void) =>
    stream<RefineState>('/api/tool1/refine', { state, message }, onWorking),
  rescore: (draft: string, message_type: string) =>
    request<Judge>('/api/tool1/rescore', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ draft, message_type }),
    }),
}
