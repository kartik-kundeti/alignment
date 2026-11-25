import { useEffect, useState } from 'react'

import { api, type GroupResult, type Overview } from '@/lib/api'
import { useDataset } from '@/lib/dataset'
import { AREA_TYPE, type TeamFocus } from '@/lib/teamFocus'

/** Optional team focus area in Message Coach (DECISIONS.md H1 row 18). Collapsed to one line of text by default;
 *  it guides how the versions are written and never changes how messages are scored. */
export function TeamFocusPicker({ value, onChange }: {
  value: TeamFocus | null
  onChange: (f: TeamFocus | null, type?: 'task_instruction' | 'performance_feedback') => void
}) {
  const [open, setOpen] = useState(false)
  const [overview, setOverview] = useState<Overview | null>(null)
  const [teamId, setTeamId] = useState('')
  const [team, setTeam] = useState<GroupResult | null>(null)
  const ds = useDataset()?.id ?? ''

  useEffect(() => { if (open && !overview) api.overview(ds).then(setOverview).catch(() => setOverview(null)) }, [open, overview, ds])
  useEffect(() => { if (teamId) api.team(teamId, ds).then(setTeam).catch(() => setTeam(null)); else setTeam(null) }, [teamId, ds])

  if (value) {
    return (
      <div className="mt-4 flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm text-fg">
        <span className="font-semibold">Team focus:</span>
        <span>{value.team} · {value.area}</span>
        <span className="text-note">Guides the writing only. Scoring does not change.</span>
        <button onClick={() => { onChange(null); setOpen(false) }} className="font-medium text-brand-accent hover:underline">Remove</button>
      </div>
    )
  }
  if (!open) {
    return (
      <button onClick={() => setOpen(true)} className="mt-4 text-sm font-medium text-fg hover:text-brand-accent">
        + Writing to a team? Add one of its focus areas (optional)
      </button>
    )
  }
  const teams = (overview?.teams ?? []).filter((t) => !t.suppressed && t.theme_count > 0)
  const areas = team?.themes ?? []
  const field = 'border-0 border-b border-navy/25 bg-transparent py-1.5 text-[15px] text-fg outline-none focus:border-brand-accent'
  return (
    <div className="mt-4 flex flex-wrap items-end gap-x-5 gap-y-3 text-sm">
      <label className="flex flex-col gap-1">
        <span className="font-medium text-fg">Team</span>
        <select value={teamId} onChange={(e) => setTeamId(e.target.value)} className={field}>
          <option value="">Choose a team…</option>
          {teams.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>
      </label>
      <label className="flex flex-col gap-1">
        <span className="font-medium text-fg">Focus area</span>
        <select disabled={!areas.length} value="" className={field} onChange={(e) => {
          const a = areas.find((x) => x.item_id === e.target.value)
          if (a && team) onChange({ team: team.name, area: a.label, area_id: a.item_id, habits: a.practice }, AREA_TYPE[a.item_id])
        }}>
          <option value="">{teamId ? 'Choose an area…' : 'Pick a team first'}</option>
          {areas.map((a) => <option key={a.item_id} value={a.item_id}>{a.label} ({a.status.toLowerCase()})</option>)}
        </select>
      </label>
      <button onClick={() => setOpen(false)} className="pb-2 font-medium text-fg hover:text-brand-accent">Cancel</button>
    </div>
  )
}
