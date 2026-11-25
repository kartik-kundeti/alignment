/** Carrying a Team Diagnostic focus area into Message Coach (DECISIONS.md H1 row 18).
 *  Only names and habits travel: no scores or survey answers. The manager chooses whether to use it. */
export type TeamFocus = { team: string; area: string; area_id: string; habits: string[] }

/** The message type each area is practised in, from the rubric its habits come from. */
export const AREA_TYPE: Record<string, 'task_instruction' | 'performance_feedback'> = {
  Q01: 'task_instruction',        // say what finished looks like, give a due date (D1, D2)
  Q02: 'task_instruction',        // point to the information or person who can help (D4)
  Q07: 'task_instruction',        // ask for input, say what happens with it (D3, D5)
  Q04: 'performance_feedback',    // praise the specific work (F1, F2)
  Q06: 'performance_feedback',    // a concrete next step for improving (F4)
  Q11: 'performance_feedback',    // compare progress with the goal or last result (F3)
}
