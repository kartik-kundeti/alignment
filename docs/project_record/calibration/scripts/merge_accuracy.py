"""Merges the accuracy-set rater workbooks (one per rater, sheets 'B1 Generated - Task' and so on).

Rater names become the same R1, R2, ... aliases used for the calibration set, so results line up.
Only sheets of the requested batch are read. Blank cells stay missing; the example row is ignored.

Usage: python calibration/scripts/merge_accuracy.py --batch 1
Output: calibration/accuracy/results/human_ratings_b<batch>.csv
"""
import argparse
import csv
import re
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
ACC = ROOT / "calibration" / "accuracy"
CODES = {"D1", "D2", "D3", "D4", "D5", "F1", "F2", "F3", "F4", "F5"}
TYPE = {"Task": "task_instruction", "Feedback": "performance_feedback"}


def aliases():
    names = set()
    for f in (ROOT / "calibration").glob("**/rater_workbooks/*_rater_*.xlsx"):
        names.add(re.search(r"_rater_(.+)\.xlsx$", f.name).group(1))
    names -= {"A", "B", "C", "D"}
    return {n: f"R{i}" for i, n in enumerate(sorted(names), start=1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, default=1)
    args = ap.parse_args()
    alias = aliases()
    rows = []
    for f in sorted((ACC / "rater_workbooks").glob("accuracy_rater_*.xlsx")):
        name = re.search(r"_rater_(.+)\.xlsx$", f.name).group(1)
        if name not in alias:
            continue
        wb = load_workbook(f, data_only=True)
        for sheet in wb.sheetnames:
            m = re.match(rf"B{args.batch} (Generated|Public) - (Task|Feedback)$", sheet)
            if not m:
                continue
            ws = wb[sheet]
            header = [c.value for c in ws[1]]
            cols = [(i, h.split()[0]) for i, h in enumerate(header) if h and h.split()[0] in CODES and "context" not in h]
            for r in ws.iter_rows(min_row=3, values_only=True):
                if not r[0]:
                    continue
                abstain = r[2].strip() if isinstance(r[2], str) else ""
                for i, code in cols:
                    v, ctx = r[i], r[i + 1]
                    score, na = None, False
                    if isinstance(v, (int, float)) and 1 <= v <= 5:
                        score = int(v)
                    elif isinstance(v, str) and v.strip().isdigit() and 1 <= int(v) <= 5:
                        score = int(v)
                    elif isinstance(v, str) and v.strip().upper() in ("N/A", "NA"):
                        na = True
                    rows.append({"batch": args.batch, "half": m.group(1).lower(), "rater": alias[name], "msg_id": r[0],
                                 "message_type": TYPE[m.group(2)], "dimension": code, "score": score, "na": na,
                                 "context": isinstance(ctx, str) and ctx.strip().upper() == "Y", "abstain": abstain})
    out = ACC / "results" / f"human_ratings_b{args.batch}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    raters = sorted({r["rater"] for r in rows})
    filled = {rt: sum(1 for r in rows if r["rater"] == rt and (r["score"] or r["na"] or r["abstain"])) for rt in raters}
    print(f"raters {raters}; cells per rater {sum(1 for r in rows if r['rater'] == raters[0])}; filled {filled} -> {out}")


if __name__ == "__main__":
    main()
