"""Rater agreement on an accuracy batch, and a sheet for settling the answer key.

Per message and dimension, each rater's value is a score 1-5, N/A, or ABSTAIN (message-level abstain).
Proposed key (team judgment, DECISIONS.md F1 row 23):
- all raters give the same value -> that value ("unanimous")
- numeric scores spread by exactly 1 with a clear majority -> the majority value ("auto, spread 1"); ties go to discuss
- anything else (spread 2+, or a mix of scores, N/A, and abstain) -> "discuss": the team settles it
Also prints Krippendorff's alpha (ordinal) among raters per dimension, for comparison with the first calibration.

Usage: python calibration/scripts/answer_key_sheet.py --batch 1
Output: calibration/accuracy/results/answer_key_b<batch>.xlsx
"""
import argparse
import csv
import json
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

import krippendorff
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[2]
ACC = ROOT / "calibration" / "accuracy"
F = "Arial"
HEAD = PatternFill("solid", fgColor="1F3864")
INP = PatternFill("solid", fgColor="FFF2CC")
thin = Side(style="thin", color="BFBFBF")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, default=1)
    args = ap.parse_args()
    rows = list(csv.DictReader((ACC / "results" / f"human_ratings_b{args.batch}.csv").open(encoding="utf-8")))
    msgs = {json.loads(l)["msg_id"]: json.loads(l) for l in (ACC / "accuracy_messages.jsonl").open(encoding="utf-8")}
    raters = sorted({r["rater"] for r in rows})
    vals = defaultdict(dict)
    for r in rows:
        v = "ABSTAIN" if r["abstain"] else (r["score"] if r["score"] else ("N/A" if r["na"] == "True" else None))
        if v is not None:
            vals[(r["msg_id"], r["dimension"])][r["rater"]] = v

    # Rater agreement per dimension (numeric scores only)
    print("Rater agreement (Krippendorff alpha, ordinal) by dimension:")
    for dim in ["D1", "D2", "D3", "D4", "D5", "F1", "F2", "F3", "F4", "F5"]:
        keys = [k for k in vals if k[1] == dim]
        mat = np.array([[float(vals[k][r]) if vals[k].get(r, "").isdigit() else np.nan for r in raters] for k in keys]).T
        a = None
        if mat.size and np.sum(np.sum(~np.isnan(mat), axis=0) >= 2) >= 2:
            try:
                a = krippendorff.alpha(reliability_data=mat, level_of_measurement="ordinal", value_domain=[1, 2, 3, 4, 5])
            except Exception:
                a = None
        print(f"  {dim}: {'n/a' if a is None else f'{a:.2f}'}  (messages {len(keys)})")

    out_rows, status_count = [], Counter()
    for (mid, dim), v in sorted(vals.items(), key=lambda kv: (msgs[kv[0][0]]["message_type"], kv[0][0], kv[0][1])):
        given = list(v.values())
        nums = [int(x) for x in given if x.isdigit()]
        top, top_n = Counter(given).most_common(1)[0]
        if len(set(given)) == 1:
            key, status = given[0], "unanimous"
        elif top_n >= 2 and top_n > len(given) / 2:
            key, status = top, "majority"   # DECISIONS.md F1 row 23 (changed): a majority value is the key
        else:
            key, status = None, "discuss"   # every rater gave a different value (or a 1-1 tie)
        status_count[status] += 1
        out_rows.append([mid, msgs[mid]["message_type"].replace("_", " "), dim, msgs[mid]["message"],
                         *[v.get(r, "") for r in raters], status, key, None])
    print("\nAnswer key status:", dict(status_count))

    wb = Workbook()
    ws = wb.active
    ws.title = "Settle the key"
    headers = ["msg_id", "Type", "Dim", "Message", *raters, "Status", "Answer key", "Note (why)"]
    ws.append(headers)
    for row in out_rows:
        ws.append(row)
    for c in ws[1]:
        c.font = Font(name=F, bold=True, color="FFFFFF")
        c.fill = HEAD
        c.alignment = Alignment(wrap_text=True)
        c.border = BOX
    key_col = len(headers) - 1
    for row in ws.iter_rows(min_row=2):
        disc = row[key_col - 2].value == "discuss"
        for c in row:
            c.font = Font(name=F, bold=(disc and c.column == key_col - 1))
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = BOX
        if disc:
            row[key_col - 1].fill = INP
            row[key_col].fill = INP
    dv = DataValidation(type="list", formula1='"1,2,3,4,5,N/A,ABSTAIN"', allow_blank=True)
    ws.add_data_validation(dv)
    col = ws.cell(row=1, column=key_col).column_letter
    dv.add(f"{col}2:{col}{ws.max_row}")
    for i, w in enumerate([12, 18, 6, 70, *([7] * len(raters)), 14, 12, 40], start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w
    ws.freeze_panes = "E2"
    ws.auto_filter.ref = ws.dimensions
    info = wb.create_sheet("How to use")
    for a, b in [("What this is", "The answer key for batch 1 of the accuracy set. The AI judge will be compared with it."),
                 ("Rows to settle", "Filter Status = 'discuss'. Agree one value as a team and type it in 'Answer key' (yellow). Add a short note."),
                 ("Other rows", "'unanimous' rows are filled from the raters. 'majority' rows take the value most raters gave."),
                 ("Values", "1 to 5, N/A (dimension does not apply), or ABSTAIN (the whole message should not be scored)."),
                 ("Judge scores", "Left out on purpose, so the key reflects the team's reading only.")]:
        info.append([a, b])
    for r in info.iter_rows():
        r[0].font = Font(name=F, bold=True)
        r[1].font = Font(name=F)
        r[1].alignment = Alignment(wrap_text=True)
    info.column_dimensions["A"].width = 16
    info.column_dimensions["B"].width = 100
    path = ACC / "results" / f"answer_key_b{args.batch}.xlsx"
    wb.save(path)
    print("saved", path)


if __name__ == "__main__":
    main()
