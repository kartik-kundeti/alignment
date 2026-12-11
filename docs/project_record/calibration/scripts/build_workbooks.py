"""Builds one rating workbook per rater from a messages file (DECISIONS.md F1 row 13).

Each rater gets their own copy, with messages in a different seeded order, so nobody sees
anyone else's scores. Raters see only the message text, never its source or scenario.

Usage: python calibration/scripts/build_workbooks.py <messages.jsonl> <out_dir> <set_name> [--raters A B C D]
"""
import argparse
import json
import random
import re
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tool1.rubrics import PERFORMANCE_FEEDBACK, TASK_INSTRUCTION  # noqa: E402

FONT = "Arial"
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
HEAD_FILL = PatternFill("solid", fgColor="1F3864")
EX_FILL = PatternFill("solid", fgColor="EDEDED")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

SHORT = {
    "D1_outcome_specificity": "D1 Outcome", "D2_time_frame": "D2 Time frame", "D3_rationale": "D3 Rationale",
    "D4_how_to": "D4 How-to", "D5_progress_check": "D5 Progress check",
    "F1_task_focus": "F1 Task focus", "F2_specificity": "F2 Specificity", "F3_progress_vs_standard": "F3 Progress vs standard",
    "F4_next_step": "F4 Next step", "F5_no_self_threat": "F5 No self-threat",
}

EXAMPLES = {
    "task_instruction": ("EXAMPLE", "can u redo the shelf labels in aisle 4 before the walk-thru tmrw 9am, use the new price sheet. thx",
                         "", [4, 5, 1, "N/A", 1], ["Y", "", "", "", ""], "Example row only, with illustrative scores. Do not score."),
    "performance_feedback": ("EXAMPLE", "Good job on the vendor call today, you kept it on track. Next time send the recap the same day.",
                             "", [5, 4, 1, 5, 5], ["", "", "Y", "", ""], "Example row only, with illustrative scores. Do not score."),
}

INSTRUCTIONS = [
    ("How to rate", None),
    ("1", "Rate every message on every dimension, using only what is written in the message. Do not guess at context the message does not give."),
    ("2", "Use the 1 to 5 scale. The 'Quick reference' sheet describes each level for every dimension. Choose N/A only when the rubric's N/A rule says the dimension does not apply to this message. If it applies but the feature is missing, score 1."),
    ("3", "After each score, put Y in the 'context?' column if knowing the situation behind the message would change your score. Leave it blank otherwise. You still give the score."),
    ("4", "If a message is not the type on its sheet, or is too short to judge, choose a reason in 'Abstain' and leave the scores blank."),
    ("5", "Typos, informal tone, emoji, and length do not raise or lower any score."),
    ("6", "Work alone. Do not discuss messages with other raters until everyone has finished."),
    ("Legend", None),
    ("Yellow cells", "Cells you fill in. Everything else is fixed."),
    ("Grey row", "A worked example showing the format. It is not part of the set and is ignored."),
]


def descriptors(rubric_text: str, dims: tuple[str, ...]) -> dict[str, dict[int, str]]:
    """Reads the '- **N.** text' descriptor lines under each dimension heading of the rubric."""
    out = {}
    sections = re.split(r"\n### ", rubric_text)
    for key in dims:
        code = key.split("_")[0]
        sec = next(s for s in sections if s.startswith(code + "."))
        levels = dict((int(n), t.strip()) for n, t in re.findall(r"^- \*\*(\d)\.\*\* (.+)$", sec, flags=re.M))
        assert set(levels) == {1, 2, 3, 4, 5}, (key, levels.keys())
        out[key] = levels
    return out


def style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF")
        cell.fill = HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = BOX


def rating_sheet(wb, title, rubric, messages, example):
    ws = wb.create_sheet(title)
    dims = rubric.dimensions
    headers = ["msg_id", "Message", "Abstain (reason)"]
    for d in dims:
        headers += [SHORT[d], f"{SHORT[d].split()[0]} context?"]
    headers.append("Comment (optional)")
    ws.append(headers)
    style_header(ws, 1, len(headers))

    score_cols = [4 + 2 * i for i in range(len(dims))]
    rows = [example] + [(m["msg_id"], m["message"], "", [None] * len(dims), [None] * len(dims), "") for m in messages]
    for r, (mid, text, abst, scores, ctx, comment) in enumerate(rows, start=2):
        ws.cell(row=r, column=1, value=mid)
        ws.cell(row=r, column=2, value=text)
        ws.cell(row=r, column=3, value=abst or None)
        for i, c in enumerate(score_cols):
            ws.cell(row=r, column=c, value=scores[i])
            ws.cell(row=r, column=c + 1, value=ctx[i] or None)
        ws.cell(row=r, column=len(headers), value=comment or None)
        for c in range(1, len(headers) + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = Font(name=FONT, italic=(r == 2), color="595959" if r == 2 else "000000")
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = BOX
            if r == 2:
                cell.fill = EX_FILL
            elif c >= 3:
                cell.fill = INPUT_FILL

    last = max(len(rows) + 1, 3)
    abstain_dv = DataValidation(type="list", formula1='"Not this message type,Too short to judge"', allow_blank=True)
    score_dv = DataValidation(type="list", formula1='"1,2,3,4,5"', allow_blank=True)
    d4_dv = DataValidation(type="list", formula1='"1,2,3,4,5,N/A"', allow_blank=True)
    ctx_dv = DataValidation(type="list", formula1='"Y"', allow_blank=True)
    for dv in (abstain_dv, score_dv, d4_dv, ctx_dv):
        dv.showErrorMessage = True
        ws.add_data_validation(dv)
    abstain_dv.add(f"C3:C{last}")
    for i, c in enumerate(score_cols):
        col = ws.cell(row=1, column=c).column_letter
        ctx_col = ws.cell(row=1, column=c + 1).column_letter
        d4_dv.add(f"{col}3:{col}{last}")  # rubric v1.2: N/A allowed on every dimension under its N/A rule
        ctx_dv.add(f"{ctx_col}3:{ctx_col}{last}")

    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 70
    ws.column_dimensions["C"].width = 18
    for c in range(4, len(headers)):
        ws.column_dimensions[ws.cell(row=1, column=c).column_letter].width = 11
    ws.column_dimensions[ws.cell(row=1, column=len(headers)).column_letter].width = 30
    ws.row_dimensions[1].height = 45
    ws.freeze_panes = "C2"


def reference_sheet(wb):
    ws = wb.create_sheet("Quick reference")
    ws.append(["Dimension", "5", "4", "3", "2", "1"])
    style_header(ws, 1, 6)
    for rubric in (TASK_INSTRUCTION, PERFORMANCE_FEEDBACK):
        desc = descriptors(rubric.text(), rubric.dimensions)
        for key in rubric.dimensions:
            ws.append([SHORT[key]] + [desc[key][lvl] for lvl in (5, 4, 3, 2, 1)])
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.font = Font(name=FONT, bold=cell.column == 1)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = BOX
    ws.column_dimensions["A"].width = 22
    for col in "BCDEF":
        ws.column_dimensions[col].width = 38
    ws.append([])
    ws.append(["N/A only when the dimension does not apply (see each dimension's N/A rule in the rubric); a missing feature scores 1. "
               "D4 is scored only when the message signals the task is new to the reader. Generic praise with no specific work named: abstain. "
               "Source: rubric_task_instruction.md v1.2 and rubric_performance_feedback.md v1.2 (team judgment)."])
    ws.cell(row=ws.max_row, column=1).font = Font(name=FONT, italic=True)
    ws.freeze_panes = "B2"


def build(messages, set_name, rater, seed, out_dir: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Instructions"
    ws["A1"] = f"Tool 1 calibration set, {set_name}"
    ws["A1"].font = Font(name=FONT, bold=True, size=14)
    ws["A2"], ws["B2"] = "Rater", rater
    ws["A3"], ws["B3"] = "Rater name (fill in)", None
    ws["B3"].fill = INPUT_FILL
    r = 5
    for a, b in INSTRUCTIONS:
        ws.cell(row=r, column=1, value=a).font = Font(name=FONT, bold=b is None or a in ("Yellow cells", "Grey row"))
        if b:
            ws.cell(row=r, column=2, value=b).alignment = Alignment(wrap_text=True)
            ws.cell(row=r, column=2).font = Font(name=FONT)
        r += 1
    for cell in ("A2", "B2", "A3"):
        ws[cell].font = Font(name=FONT, bold=cell.startswith("A"))
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 110

    rng = random.Random(f"{seed}-{rater}")
    for title, rubric in (("Task instructions", TASK_INSTRUCTION), ("Performance feedback", PERFORMANCE_FEEDBACK)):
        msgs = [m for m in messages if m["message_type"] == rubric.message_type]
        rng.shuffle(msgs)
        rating_sheet(wb, title, rubric, msgs, EXAMPLES[rubric.message_type])
    reference_sheet(wb)

    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"calibration_{set_name}_rater_{rater}.xlsx"
    wb.save(path)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("messages")
    ap.add_argument("out_dir")
    ap.add_argument("set_name")
    ap.add_argument("--raters", nargs="+", default=["A", "B", "C", "D"])
    ap.add_argument("--seed", type=int, default=20261017)
    args = ap.parse_args()
    messages = [json.loads(l) for l in Path(args.messages).open(encoding="utf-8") if l.strip()]
    for rater in args.raters:
        print(build(messages, args.set_name, rater, args.seed, Path(args.out_dir)))


if __name__ == "__main__":
    main()
