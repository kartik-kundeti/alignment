"""Merges the returned rater workbooks into one long table of human ratings.

Reads every calibration_<set>_rater_<name>.xlsx in calibration/<set>/rater_workbooks/.
Rater names are replaced by R1, R2, ... in all outputs so results can be shared.
Blank cells are kept as missing; the example row is ignored.

Output: calibration/results/human_ratings.csv
        (set, rater, msg_id, message_type, dimension, score, na, context, abstain)
"""
import csv
import re
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "calibration" / "results" / "human_ratings.csv"
SHEETS = {"Task instructions": "task_instruction", "Performance feedback": "performance_feedback"}
CODES = {"D1", "D2", "D3", "D4", "D5", "F1", "F2", "F3", "F4", "F5"}


def main():
    files = sorted((ROOT / "calibration").glob("*/rater_workbooks/calibration_*_rater_*.xlsx"))
    names = sorted({re.search(r"_rater_(.+)\.xlsx$", f.name).group(1) for f in files})
    alias = {n: f"R{i}" for i, n in enumerate(names, start=1)}
    rows = []
    for f in files:
        set_name = f.parent.parent.name
        rater = alias[re.search(r"_rater_(.+)\.xlsx$", f.name).group(1)]
        wb = load_workbook(f, data_only=True)
        for sheet, mtype in SHEETS.items():
            ws = wb[sheet]
            header = [c.value for c in ws[1]]
            score_cols = [(i, h.split()[0]) for i, h in enumerate(header) if h and h.split()[0] in CODES and "context" not in h]
            for r in ws.iter_rows(min_row=3, values_only=True):
                msg_id = r[0]
                if not msg_id:
                    continue
                abstain = (r[2] or "").strip() if isinstance(r[2], str) else ""
                for i, code in score_cols:
                    v, ctx = r[i], r[i + 1]
                    score, na = None, False
                    if isinstance(v, (int, float)) and 1 <= v <= 5:
                        score = int(v)
                    elif isinstance(v, str) and v.strip().isdigit() and 1 <= int(v) <= 5:
                        score = int(v)
                    elif isinstance(v, str) and v.strip().upper() in ("N/A", "NA"):
                        na = True
                    rows.append({"set": set_name, "rater": rater, "msg_id": msg_id, "message_type": mtype, "dimension": code,
                                 "score": score, "na": na, "context": isinstance(ctx, str) and ctx.strip().upper() == "Y",
                                 "abstain": abstain})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(files)} workbooks, raters {sorted(alias.values())}, {len(rows)} rating cells -> {OUT}")


if __name__ == "__main__":
    main()
