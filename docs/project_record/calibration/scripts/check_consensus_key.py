"""Checks the current judge (rubric v1.2) against the team's consensus answer key from the rater meeting.

Runs the judge three times on each message in calibration/results/consensus_key.csv and compares the
median score (or N/A, or abstain) with the key. Small n: this is a spot check, not a reliability study.
Output: calibration/results/consensus_check.csv and a printed summary.
"""
import csv
import json
import statistics as st
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tool1.judge import judge  # noqa: E402
from tool1.llm import LLM  # noqa: E402

RES = ROOT / "calibration" / "results"
RUNS = 3


def main():
    key = list(csv.DictReader((RES / "consensus_key.csv").open(encoding="utf-8")))
    msgs = {}
    for path in (ROOT / "calibration" / "generated" / "generated_messages.jsonl", ROOT / "calibration" / "public" / "public_messages.jsonl"):
        for line in path.open(encoding="utf-8"):
            m = json.loads(line)
            msgs[m["msg_id"]] = m
    llm = LLM()
    ids = sorted({k["msg_id"] for k in key})
    jobs = [(mid, run) for mid in ids for run in range(RUNS)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda j: (j[0], judge(msgs[j[0]]["message"], msgs[j[0]]["message_type"], llm=llm)), jobs))
    by_msg = {}
    for mid, r in results:
        by_msg.setdefault(mid, []).append(r)

    out, hits = [], 0
    for k in key:
        runs = by_msg[k["msg_id"]]
        if sum(r.abstain for r in runs) > RUNS / 2:
            judge_val = "ABSTAIN"
        else:
            dims = [d for r in runs if not r.abstain for kk, d in r.dimensions.items() if kk.startswith(k["dimension"] + "_")]
            scores = [d["score"] for d in dims if d["status"] == "scored"]
            judge_val = "N/A" if len(scores) <= len(dims) / 2 else str(round(st.median(scores)))
        kv = str(k["key_score"])
        match = judge_val == kv
        near = match or (judge_val.isdigit() and kv.isdigit() and abs(int(judge_val) - int(kv)) <= 1)
        hits += match
        out.append({**k, "judge": judge_val, "exact": match, "within_one": near})
    with (RES / "consensus_check.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    for o in out:
        print(f"{o['msg_id']:12} {o['dimension']}  key={o['key_score']:8} judge={o['judge']:8} {'match' if o['exact'] else ('within 1' if o['within_one'] else 'MISS')}")
    print(f"\nExact: {hits}/{len(out)}   Within one (or same N/A/abstain): {sum(o['within_one'] for o in out)}/{len(out)}")


if __name__ == "__main__":
    main()
