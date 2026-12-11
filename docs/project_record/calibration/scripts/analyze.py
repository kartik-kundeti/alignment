"""Calibration analysis: how well the judge agrees with human raters (DECISIONS.md F1 rows 8, 13).

Inputs:  calibration/results/human_ratings.csv (merge_ratings.py)
         calibration/results/judge_runs.jsonl  (run_judge.py)
Outputs: calibration/results/agreement_by_dimension.csv and calibration/results/calibration_report.md

Per dimension and set:
- Human-human agreement: Krippendorff's alpha (ordinal) across raters who scored the message.
- Judge vs people: the judge's median score over runs against the mean of the human scores:
  exact agreement with the rounded human mean, agreement within one point, mean absolute error,
  mean signed difference (judge minus people), and Spearman correlation.
- Alpha with the judge added as one more rater, against alpha among people only.
- Judge repeatability: share of messages where every run gave the same score.
- Context gap: share of human scores ticked "context would change my score".
- Length bias: Spearman correlation of (judge minus people) with message length in words.
Also: D4 N/A agreement, abstention agreement, and label agreement using the rubric's label rule.
Messages a rater marked as abstain are left out of that rater's scores.
"""
import csv
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import krippendorff
import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tool1.rubrics import LABEL_RULES, PERFORMANCE_FEEDBACK, TASK_INSTRUCTION  # noqa: E402

RES = ROOT / "calibration" / "results"
KEY = {k.split("_")[0]: k for k in TASK_INSTRUCTION.dimensions + PERFORMANCE_FEEDBACK.dimensions}


def load():
    human = defaultdict(dict)       # (set, msg, dim) -> {rater: score}
    na = defaultdict(dict)          # (set, msg) -> {rater: True/False} for D4
    ctx = defaultdict(list)         # dim -> [bool]
    habst = defaultdict(dict)       # (set, msg) -> {rater: bool}
    for r in csv.DictReader((RES / "human_ratings.csv").open(encoding="utf-8")):
        k = (r["set"], r["msg_id"])
        abst = bool(r["abstain"])
        if r["score"] or r["na"] == "True" or abst:
            habst[k][r["rater"]] = abst
        if abst:
            continue
        if r["score"]:
            human[(r["set"], r["msg_id"], r["dimension"])][r["rater"]] = int(r["score"])
            ctx[r["dimension"]].append(r["context"] == "True")
        if r["dimension"] == "D4" and (r["score"] or r["na"] == "True"):
            na[k][r["rater"]] = r["na"] == "True"
    judge = defaultdict(list)       # (set, msg, dim) -> [scores over runs]
    jstatus = defaultdict(list)     # (set, msg, dim) -> [status over runs]
    jabst, jlabel, words, mtype = defaultdict(list), defaultdict(list), {}, {}
    for line in (RES / "judge_runs.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        if r["status"] != "ok":
            continue
        k = (r["set"], r["msg_id"])
        words[k], mtype[k] = r["n_words"], r["message_type"]
        jabst[k].append(r["abstain"])
        jlabel[k].append(r["label"])
        for key, d in r["dimensions"].items():
            code = key.split("_")[0]
            jstatus[(r["set"], r["msg_id"], code)].append(d["status"])
            if d["score"] is not None and not r["abstain"]:
                judge[(r["set"], r["msg_id"], code)].append(d["score"])
    return human, na, ctx, habst, judge, jstatus, jabst, jlabel, words, mtype


def alpha(matrix):
    m = np.array(matrix, dtype=float)
    if m.shape[1] < 2 or np.sum(np.sum(~np.isnan(m), axis=0) >= 2) < 2:
        return None
    try:
        return float(krippendorff.alpha(reliability_data=m, level_of_measurement="ordinal", value_domain=[1, 2, 3, 4, 5]))
    except Exception:
        return None


def fmt(x, pct=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "n/a"
    return f"{x:.0%}" if pct else f"{x:.2f}"


def main():
    human, na, ctx, habst, judge, jstatus, jabst, jlabel, words, mtype = load()
    raters = sorted({r for v in human.values() for r in v})
    rows = []
    for set_name in ("generated", "public", "both"):
        for code in KEY:
            keys = [k for k in human if k[2] == code and (set_name == "both" or k[0] == set_name)]
            pairs, h_mat, hj_mat, diffs, lens = [], [], [], [], []
            for k in keys:
                hs = human[k]
                h_mat.append([hs.get(r, np.nan) for r in raters])
                js = judge.get(k, [])
                jmed = float(np.median(js)) if js else np.nan
                hj_mat.append([hs.get(r, np.nan) for r in raters] + [round(jmed) if js else np.nan])
                if js and hs:
                    hm = st.mean(hs.values())
                    pairs.append((hm, jmed))
                    diffs.append(jmed - hm)
                    lens.append(words[(k[0], k[1])])
            if not keys:
                continue
            rep = [len(set(judge[k])) == 1 for k in keys if len(judge.get(k, [])) >= 2]
            hm = np.array([p[0] for p in pairs])
            jm = np.array([p[1] for p in pairs])
            rho = spearmanr(hm, jm).statistic if len(pairs) >= 5 and np.std(hm) > 0 and np.std(jm) > 0 else None
            lrho = spearmanr(lens, diffs).statistic if len(diffs) >= 5 and np.std(diffs) > 0 else None
            rows.append({
                "set": set_name, "dimension": code, "n_messages": len(pairs),
                "alpha_people": alpha(np.array(h_mat).T),
                "alpha_people_plus_judge": alpha(np.array(hj_mat).T),
                "exact_agreement": float(np.mean(np.round(hm) == jm)) if len(pairs) else None,
                "within_one": float(np.mean(np.abs(hm - jm) <= 1)) if len(pairs) else None,
                "mae": float(np.mean(np.abs(hm - jm))) if len(pairs) else None,
                "mean_judge_minus_people": float(np.mean(jm - hm)) if len(pairs) else None,
                "spearman": rho,
                "judge_repeatability": float(np.mean(rep)) if rep else None,
                "context_tick_rate": float(np.mean(ctx[code])) if ctx[code] and set_name == "both" else None,
                "length_bias_spearman": lrho,
            })
    with (RES / "agreement_by_dimension.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # D4 applicability: people N/A (majority) vs judge not assessable (majority of runs)
    d4 = []
    for k, votes in na.items():
        st_runs = jstatus.get((k[0], k[1], "D4"), [])
        if votes and st_runs:
            d4.append((sum(votes.values()) > len(votes) / 2, sum(s != "scored" for s in st_runs) > len(st_runs) / 2))
    # Abstention: any person abstained vs judge abstained (majority of runs)
    ab = []
    for k, votes in habst.items():
        if k in jabst:
            ab.append((sum(votes.values()) > len(votes) / 2, sum(jabst[k]) > len(jabst[k]) / 2))
    # Label: rubric label rule on rounded human means vs the judge's most common label
    lab = []
    for k in jlabel:
        dims = TASK_INSTRUCTION.dimensions if mtype[k] == "task_instruction" else PERFORMANCE_FEEDBACK.dimensions
        hs = {}
        for key in dims:
            v = human.get((k[0], k[1], key.split("_")[0]), {})
            hs[key] = round(st.mean(v.values())) if v else None
        if all(v is None for v in hs.values()) or (mtype[k] == "performance_feedback" and None in hs.values()):
            continue
        if mtype[k] == "task_instruction" and (hs["D1_outcome_specificity"] is None or hs["D2_time_frame"] is None):
            continue
        hl = LABEL_RULES[mtype[k]](hs)
        jl = max(set(jlabel[k]), key=jlabel[k].count)
        lab.append((k[0], hl, jl))

    both = [r for r in rows if r["set"] == "both"]
    lines = [
        "# Tool 1 judge calibration report",
        "",
        f"Raters: {len(raters)} people ({', '.join(raters)}), names withheld. Messages: generated and public sets, analyzed separately and together.",
        "Not every rater scored every message; each statistic uses whatever was filled in (n_messages).",
        "",
        "## Judge against people, both sets, by dimension",
        "",
        "| Dim | n | Alpha people | Alpha people + judge | Exact | Within 1 | MAE | Judge minus people | Spearman | Judge repeatability | Context ticks | Length bias |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in both:
        lines.append(f"| {r['dimension']} | {r['n_messages']} | {fmt(r['alpha_people'])} | {fmt(r['alpha_people_plus_judge'])} | "
                     f"{fmt(r['exact_agreement'], True)} | {fmt(r['within_one'], True)} | {fmt(r['mae'])} | {fmt(r['mean_judge_minus_people'])} | "
                     f"{fmt(r['spearman'])} | {fmt(r['judge_repeatability'], True)} | {fmt(r['context_tick_rate'], True)} | {fmt(r['length_bias_spearman'])} |")
    for s in ("generated", "public"):
        lines += ["", f"## {s.capitalize()} set only", "", "| Dim | n | Alpha people | Exact | Within 1 | Judge minus people | Spearman |", "|---|---|---|---|---|---|---|"]
        for r in rows:
            if r["set"] == s:
                lines.append(f"| {r['dimension']} | {r['n_messages']} | {fmt(r['alpha_people'])} | {fmt(r['exact_agreement'], True)} | "
                             f"{fmt(r['within_one'], True)} | {fmt(r['mean_judge_minus_people'])} | {fmt(r['spearman'])} |")
    agree = lambda xs: (sum(a == b for a, b in xs) / len(xs)) if xs else None
    lines += ["", "## Applicability, abstention, and label", "",
              f"- D4 not assessable: people (majority) and judge agree on {fmt(agree(d4), True)} of {len(d4)} task messages. "
              f"People said N/A on {sum(a for a, _ in d4)}, the judge on {sum(b for _, b in d4)}.",
              f"- Abstention: people (majority) and judge agree on {fmt(agree(ab), True)} of {len(ab)} messages. "
              f"People abstained on {sum(a for a, _ in ab)}, the judge on {sum(b for _, b in ab)}.",
              f"- Label (rubric rule applied to rounded human means vs the judge's most common label): agree on "
              f"{fmt(agree([(h, j) for _, h, j in lab]), True)} of {len(lab)} messages."]
    for s in ("generated", "public"):
        sub = [(h, j) for ss, h, j in lab if ss == s]
        lines.append(f"  - {s}: {fmt(agree(sub), True)} of {len(sub)}.")
    lines += ["", "## How to read this", "",
              "- Alpha is Krippendorff's alpha for ordinal data. A commonly cited rule of thumb treats .80 and above as reliable and .667 as the lowest level for tentative conclusions (Krippendorff, 2004, *Content Analysis*, 2nd ed.). This rule of thumb was not checked against the book in this project; treat it as unverified.",
              "- If adding the judge as a rater lowers alpha a lot, the judge disagrees with people more than people disagree with each other.",
              "- Judge minus people above 0 means the judge scores higher than people on average.",
              "- Length bias near 0 means the judge's disagreement with people does not grow with message length.",
              "- Results are preliminary: raters did not complete every cell, and one rater did not score the public set."]
    (RES / "calibration_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
