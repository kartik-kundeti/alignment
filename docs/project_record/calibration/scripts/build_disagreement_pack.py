"""Builds the rater calibration "disagreement pack" (one Excel file) for the team meeting.

For each dimension below target, lists the messages where raters' scores were furthest apart,
with each rater's score (R1 to R4, names withheld). The judge's scores are deliberately left out
so people agree on their own reading first. Each dimension gets a DRAFT decision rule (team
judgment, to be accepted, edited, or rejected in the meeting).

Usage: python calibration/scripts/build_disagreement_pack.py
Output: calibration/results/rater_disagreement_pack.xlsx
"""
import csv
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "calibration" / "results"
F = "Arial"
HEAD = PatternFill("solid", fgColor="1F3864")
INP = PatternFill("solid", fgColor="FFF2CC")
thin = Side(style="thin", color="BFBFBF")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)

# Dimension: (priority, messages to show, name, draft rule). Rules are drafts for the meeting (team judgment).
PLAN = {
    "D1": (1, 3, "D1 Outcome specificity",
           "Score only what the message says. A reference to shared knowledge ('same process as usual', 'the usual report') "
           "shows the deliverable is named but not described, so it scores 3 at most. Tick context if you know more."),
    "F3": (1, 3, "F3 Progress vs standard",
           "Praise or criticism with no goal, standard, target, or earlier result scores 1, however positive or negative it is. "
           "A vague standard ('not quite there') scores 2."),
    "D4": (1, 3, "D4 How-to (new or complex tasks)",
           "Choose N/A unless the message itself signals the task is new or complex ('first time', 'haven't done this', 'new system'). "
           "Do not score D4 from your own guess that the task is hard."),
    "F4": (2, 2, "F4 Next step",
           "'Keep it up' or 'nice work' is not a next step: 1. 'Fix it' or 'needs another pass' points to change without how: 2. "
           "A direction without an action ('be more careful'): 3."),
    "F2": (2, 2, "F2 Specificity",
           "Naming only the piece of work ('the report', 'the deck') with a general verdict: 2. Naming an area ('the numbers'): 3. "
           "Naming the exact part and the issue: 4 or 5."),
    "D3": (2, 2, "D3 Rationale",
           "Naming an event or audience without what depends on it ('for the meeting', 'for the audit thing'): 3. "
           "A concrete use ('this feeds Monday's audit'): 4. Concrete use plus who relies on it: 5."),
    "F5": (3, 1, "F5 No discouraging or threatening wording",
           "Frustration not aimed at the person ('ugh', 'again') lowers F5 to 4 at most. Wording aimed at the person ('not sure you're cut out') is 2 or lower."),
    "F1": (3, 1, "F1 Task focus",
           "'Good job' with what was done ('good job keeping us up to date') is about the task. Praise of the person alone ('you're a natural') counts as about the person."),
    "D5": (3, 1, "D5 Progress check",
           "'Drop it on my desk when done' is about completion, not progress: 1. 'Keep me posted' with no time: 2. A loose time ('midweek'): 3."),
}


def main():
    msgs = {}
    for path in (ROOT / "calibration" / "generated" / "generated_messages.jsonl", ROOT / "calibration" / "public" / "public_messages.jsonl"):
        for line in path.open(encoding="utf-8"):
            m = json.loads(line)
            msgs[m["msg_id"]] = m["message"]
    scores = defaultdict(dict)
    for r in csv.DictReader((RES / "human_ratings.csv").open(encoding="utf-8")):
        if r["abstain"]:
            continue
        val = int(r["score"]) if r["score"] else ("N/A" if r["na"] == "True" else None)
        if val is not None:
            scores[(r["msg_id"], r["dimension"])][r["rater"]] = val
    raters = ["R1", "R2", "R3", "R4"]

    wb = Workbook()
    ws = wb.active
    ws.title = "Agenda"
    agenda = [
        ("Rater calibration meeting, about 60 to 90 minutes", None),
        ("Goal", "Agree how to read the rubric levels, so that four people give similar scores to the same message."),
        ("1", "Priority 1 dimensions (D1, F3, D4): for each message, every rater says their score and why. Agree on a score and on the rule behind it."),
        ("2", "Priority 2 (F4, F2, D3): same, two messages each."),
        ("3", "Priority 3 (F5, F1, D5): read the draft rule; discuss only if someone disagrees."),
        ("4", "On the 'Rules' sheet, mark each draft rule Accept, Edit, or Reject, and write any edit."),
        ("5", "Afterwards, everyone scores a fresh set of messages alone. Agreement is measured against a target written down before scoring."),
        ("Notes", "Scores are shown as R1 to R4; names are withheld. The AI judge's scores are left out on purpose, so the group agrees on its own reading first. "
                  "Draft rules are team judgment and become rubric changes only after the team accepts them."),
        ("Yellow cells", "Cells to fill in during the meeting."),
    ]
    for a, b in agenda:
        ws.append([a, b])
    ws["A1"].font = Font(name=F, bold=True, size=14)
    for row in ws.iter_rows(min_row=2):
        row[0].font = Font(name=F, bold=True)
        row[1].font = Font(name=F)
        row[1].alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["B"].width = 110

    ds = wb.create_sheet("Disputed messages")
    headers = ["Priority", "Dimension", "msg_id", "Message", *raters, "Spread", "Agreed score", "Why (the reading we agreed)"]
    ds.append(headers)
    for code, (prio, n, name, _) in sorted(PLAN.items(), key=lambda kv: (kv[1][0], kv[0])):
        cands = []
        for (mid, dim), v in scores.items():
            nums = [x for x in v.values() if isinstance(x, int)]
            if dim != code or len(v) < 3:
                continue
            na_mixed = code == "D4" and any(x == "N/A" for x in v.values()) and nums
            spread = (max(nums) - min(nums)) if len(nums) >= 2 else 0
            key = (1 if na_mixed else 0, spread, st.pstdev(nums) if len(nums) >= 2 else 0)
            cands.append((key, mid, v, spread, na_mixed))
        cands.sort(reverse=True)
        for key, mid, v, spread, na_mixed in cands[:n]:
            ds.append([prio, name, mid, msgs[mid], *[v.get(r, "") for r in raters],
                       "N/A vs scored" if na_mixed else spread, None, None])
    _style(ds, headers, inputs={len(headers) - 1, len(headers)},
           widths=[9, 26, 12, 70, 6, 6, 6, 6, 12, 12, 40])
    dv = DataValidation(type="list", formula1='"1,2,3,4,5,N/A"', allow_blank=True)
    ds.add_data_validation(dv)
    dv.add(f"J2:J{max(ds.max_row, 2)}")

    rs = wb.create_sheet("Rules")
    rh = ["Priority", "Dimension", "Draft rule (team judgment)", "Decision", "Edited rule"]
    rs.append(rh)
    for code, (prio, n, name, rule) in sorted(PLAN.items(), key=lambda kv: (kv[1][0], kv[0])):
        rs.append([prio, name, rule, None, None])
    _style(rs, rh, inputs={4, 5}, widths=[9, 30, 80, 12, 50])
    dv2 = DataValidation(type="list", formula1='"Accept,Edit,Reject"', allow_blank=True)
    rs.add_data_validation(dv2)
    dv2.add(f"D2:D{rs.max_row}")

    out = RES / "rater_disagreement_pack.xlsx"
    wb.save(out)
    print("saved", out, "disputed rows:", ds.max_row - 1)


def _style(ws, headers, inputs, widths):
    for c in ws[1]:
        c.font = Font(name=F, bold=True, color="FFFFFF")
        c.fill = HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")
        c.border = BOX
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.font = Font(name=F)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = BOX
            if c.column in inputs:
                c.fill = INP
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w
    ws.freeze_panes = "D2" if "Message" in headers else "C2"


if __name__ == "__main__":
    main()
