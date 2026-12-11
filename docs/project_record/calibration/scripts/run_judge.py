"""Runs the Tool 1 judge on every calibration message, several times each (repeated-run check).

Uses tool1.judge.judge exactly as the app will. Resumable: finished (msg_id, run) pairs are skipped.
Output: calibration/results/judge_runs.jsonl, one line per message per run.

Usage: python calibration/scripts/run_judge.py --runs 3 --workers 6
"""
import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from openai import BadRequestError  # noqa: E402

from tool1.judge import judge  # noqa: E402
from tool1.llm import LLM  # noqa: E402

OUT = ROOT / "calibration" / "results" / "judge_runs.jsonl"
SETS = {"generated": ROOT / "calibration" / "generated" / "generated_messages.jsonl",
        "public": ROOT / "calibration" / "public" / "public_messages.jsonl"}
lock = threading.Lock()


def load_messages(accuracy_batch=None):
    out = []
    if accuracy_batch:
        path = ROOT / "calibration" / "accuracy" / "accuracy_messages.jsonl"
        for line in path.open(encoding="utf-8"):
            m = json.loads(line)
            if m["batch"] == accuracy_batch:
                out.append({"set": f"accuracy_b{accuracy_batch}_{m['half']}", "msg_id": m["msg_id"], "message_type": m["message_type"], "message": m["message"]})
        return out
    for set_name, path in SETS.items():
        for line in path.open(encoding="utf-8"):
            m = json.loads(line)
            out.append({"set": set_name, "msg_id": m["msg_id"], "message_type": m["message_type"], "message": m["message"]})
    return out


def one(llm, m, run):
    t0 = time.time()
    rec = {"set": m["set"], "msg_id": m["msg_id"], "message_type": m["message_type"], "run": run,
           "n_words": len(m["message"].split())}
    try:
        r = judge(m["message"], m["message_type"], llm=llm)
        rec.update({"status": "ok", "rubric_id": r.rubric_id, "abstain": r.abstain, "abstain_reason": r.abstain_reason,
                    "label": r.label, "confidence": r.confidence_level, "warnings": r.warnings,
                    "dimensions": r.dimensions})
    except BadRequestError as exc:
        rec.update({"status": "content_filter" if "content_filter" in str(exc) else "error", "error": str(exc)[:300]})
    except Exception as exc:  # recorded, not fatal, so one bad reply does not stop the run
        rec.update({"status": "error", "error": f"{type(exc).__name__}: {exc}"[:300]})
    rec["seconds"] = round(time.time() - t0, 1)
    with lock, OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(m["msg_id"], run, rec["status"], flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--accuracy-batch", type=int, default=None, help="run on accuracy-set batch N instead of the calibration set")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    global OUT
    if args.out:
        OUT = Path(args.out)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if OUT.exists():
        for line in OUT.open(encoding="utf-8"):
            r = json.loads(line)
            if r["status"] == "ok":
                done.add((r["set"], r["msg_id"], r["run"]))
    llm = LLM()
    jobs = [(m, run) for run in range(1, args.runs + 1) for m in load_messages(args.accuracy_batch) if (m["set"], m["msg_id"], run) not in done]
    print("jobs:", len(jobs), flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for m, run in jobs:
            pool.submit(one, llm, m, run)


if __name__ == "__main__":
    main()
