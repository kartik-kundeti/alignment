"""Compares the judge with the team's answer key for an accuracy batch (DECISIONS.md F1 rows 22, 23).

Judge value per message and dimension, over its runs:
- ABSTAIN if the judge abstained on most runs;
- N/A if the dimension was not assessable on most of the remaining runs;
- otherwise the median score, rounded half up.
Key value: the team's answer key (unanimous or majority). Items still marked "discuss" are left out and counted.
Within one: both numeric and at most one point apart, or both "not scored" (N/A and ABSTAIN count as the same
"not scored" outcome, because both mean no score is given; user rule 2026-10-21).
Overrides in key_overrides_b<batch>.csv replace key values, with their reasons kept.
Pass mark (row 23): within one on at least 80% of keyed scores.

Usage: python calibration/scripts/judge_vs_key.py --batch 1
Output: calibration/accuracy/results/judge_vs_key_b<batch>.csv and printed summary.
"""
import argparse
import csv
import json
import math
import statistics as st
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
ACC = ROOT / "calibration" / "accuracy" / "results"
PASS = 0.80


def judge_values(path):
    runs = defaultdict(list)
    for line in path.open(encoding="utf-8"):
        r = json.loads(line)
        if r["status"] == "ok":
            runs[r["msg_id"]].append(r)
    out = {}
    for mid, rs in runs.items():
        if sum(r["abstain"] for r in rs) > len(rs) / 2:
            for dim in rs[0]["dimensions"]:
                out[(mid, dim.split("_")[0])] = ("ABSTAIN", 1.0)
            continue
        live = [r for r in rs if not r["abstain"]]
        for dim in live[0]["dimensions"]:
            ds = [r["dimensions"][dim] for r in live]
            scores = [d["score"] for d in ds if d["status"] == "scored"]
            same = max(sum(1 for d in ds if d["status"] == s["status"] and d["score"] == s["score"]) for s in ds) / len(ds)
            if len(scores) <= len(ds) / 2:
                out[(mid, dim.split("_")[0])] = ("N/A", same)
            else:
                out[(mid, dim.split("_")[0])] = (str(math.floor(st.median(scores) + 0.5)), same)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, default=1)
    args = ap.parse_args()
    ws = load_workbook(ACC / f"answer_key_b{args.batch}.xlsx", data_only=True)["Settle the key"]
    header = [c.value for c in ws[1]]
    i_mid, i_type, i_dim, i_status, i_key = (header.index(h) for h in ("msg_id", "Type", "Dim", "Status", "Answer key"))
    halves = {json.loads(l)["msg_id"]: json.loads(l)["half"] for l in (ROOT / "calibration" / "accuracy" / "accuracy_messages.jsonl").open(encoding="utf-8")}
    jv = judge_values(ACC / f"judge_runs_b{args.batch}.jsonl")

    overrides = {}
    ov = ACC / f"key_overrides_b{args.batch}.csv"
    if ov.exists():
        overrides = {(o["msg_id"], o["dim"]): o["new_key"] for o in csv.DictReader(ov.open(encoding="utf-8"))}
    rows, skipped = [], 0
    for r in ws.iter_rows(min_row=2, values_only=True):
        key = r[i_key]
        if key in (None, "") or r[i_status] == "discuss":
            skipped += 1
            continue
        key = str(key).strip().upper() if str(key).strip().upper() in ("N/A", "ABSTAIN") else str(int(float(key)))
        key = overrides.get((r[i_mid], r[i_dim]), key)
        j, rep = jv[(r[i_mid], r[i_dim])]
        not_scored = {"N/A", "ABSTAIN"}
        exact = j == key or (j in not_scored and key in not_scored)
        within = exact or (j.isdigit() and key.isdigit() and abs(int(j) - int(key)) <= 1)
        rows.append({"msg_id": r[i_mid], "half": halves[r[i_mid]], "type": r[i_type], "dim": r[i_dim], "key": key, "judge": j,
                     "exact": exact, "within_one": within, "diff": (int(j) - int(key)) if j.isdigit() and key.isdigit() else "",
                     "judge_same_all_runs": rep == 1.0})
    with (ACC / f"judge_vs_key_b{args.batch}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def pct(xs):
        return f"{sum(xs) / len(xs):.0%}" if xs else "n/a"

    within_all = [r["within_one"] for r in rows]
    print(f"Keyed scores compared: {len(rows)} (left out, still to discuss: {skipped})")
    print(f"Within one point: {pct(within_all)}  (pass mark {PASS:.0%}: {'PASS' if sum(within_all) / len(within_all) >= PASS else 'BELOW'})")
    print(f"Exact: {pct([r['exact'] for r in rows])}   Judge gave the same answer on all 3 runs: {pct([r['judge_same_all_runs'] for r in rows])}")
    for half in ("generated", "public"):
        sub = [r for r in rows if r["half"] == half]
        print(f"  {half}: within one {pct([r['within_one'] for r in sub])}, exact {pct([r['exact'] for r in sub])} (n={len(sub)})")
    print("\nBy dimension: n, within one, exact, mean judge minus key (numeric pairs)")
    for dim in ["D1", "D2", "D3", "D4", "D5", "F1", "F2", "F3", "F4", "F5"]:
        sub = [r for r in rows if r["dim"] == dim]
        diffs = [r["diff"] for r in sub if r["diff"] != ""]
        print(f"  {dim}: n={len(sub):2d}  within one {pct([r['within_one'] for r in sub]):>4}  exact {pct([r['exact'] for r in sub]):>4}  "
              f"lean {st.mean(diffs):+.2f}" if diffs else f"  {dim}: n={len(sub):2d}  within one {pct([r['within_one'] for r in sub]):>4}  exact {pct([r['exact'] for r in sub]):>4}")
    print("\nMisses (not within one):")
    for r in rows:
        if not r["within_one"]:
            print(f"  {r['msg_id']:12} {r['dim']}  key={r['key']:8} judge={r['judge']}")


if __name__ == "__main__":
    main()
