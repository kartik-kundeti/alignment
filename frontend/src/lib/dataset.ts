/** Which survey data Team Diagnostic shows: the simulated data or an uploaded file (DECISIONS.md H1 row 12).
 *  The uploaded file lives in server memory; this browser only keeps its id for the current tab session. */
import { useSyncExternalStore } from 'react'

export type DatasetInfo = { id: string; name: string; rows?: number; teams?: number; teams_shown?: number; departments?: number; warnings?: string[] }

const KEY = 'commsalign-dataset'
const listeners = new Set<() => void>()

function read(): DatasetInfo | null {
  try {
    const raw = sessionStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as DatasetInfo) : null
  } catch { return null }
}

let current = read()

export function setDataset(info: DatasetInfo | null) {
  current = info
  try {
    if (info) sessionStorage.setItem(KEY, JSON.stringify(info))
    else sessionStorage.removeItem(KEY)
  } catch { /* storage blocked: lasts until reload */ }
  listeners.forEach((l) => l())
}

/** The uploaded data set, or null for the simulated data. */
export function useDataset(): DatasetInfo | null {
  return useSyncExternalStore((l) => { listeners.add(l); return () => { listeners.delete(l) } }, () => current)
}

/** Query string for API calls: empty for the simulated data. */
export const dsq = (ds: DatasetInfo | null, joiner: '?' | '&' = '?') => (ds ? `${joiner}dataset=${encodeURIComponent(ds.id)}` : '')
