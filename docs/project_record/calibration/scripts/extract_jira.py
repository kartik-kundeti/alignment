"""Builds the Jira task-instruction candidate pool from the partial-download issues.

Keeps Task and Sub-task issues from every instance except Mojang (public game bug reports,
not workplace requests). The draw is uniform over all eligible issues in the full dump. Keeps descriptions of 15 to 200 words
with no code or log blocks. The output is a CANDIDATE pool for screening and team review.

Usage: python calibration/scripts/read_jira_dump.py extract
       python calibration/scripts/extract_jira.py
"""
import json
import random
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "interim" / "jira_tasks_full.jsonl"
OUT = ROOT / "data" / "interim" / "jira_candidates.jsonl"
EXCLUDED = {"Mojang"}  # public game bug reports, not workplace requests
TYPES = {"Task", "Sub-task"}
CODEY = re.compile(r"\{code|\{noformat|```|Exception|stack ?trace|^\s*at [\w.$]+\(", re.I | re.M)


def main(cap: int = 400, seed: int = 20261017):
    pool = []
    for line in SRC.open(encoding="utf-8"):
        r = json.loads(line)
        if r["repo"] in EXCLUDED or r["issuetype"] not in TYPES:
            continue
        text = r["description"].strip()
        words = len(text.split())
        if not 15 <= words <= 200 or CODEY.search(text) or text.count("http") > 2:
            continue
        pool.append({"source": f"jira ({r['repo']})", "source_ref": r["key"], "subject": r["summary"],
                     "message_type_guess": "task_instruction", "text": text, "n_words": words})
    print("candidates by instance:", Counter(p["source"] for p in pool))
    random.Random(seed).shuffle(pool)
    with OUT.open("w", encoding="utf-8") as f:
        for p in pool[:cap]:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    print("kept", min(cap, len(pool)))


if __name__ == "__main__":
    main()
