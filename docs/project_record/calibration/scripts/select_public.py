"""Selects the public calibration messages from the screened candidates (DECISIONS.md F1 rows 12 to 16).

Eligible: the model's type screen matches the target type, the redaction checks raised no flag, and the
stricter fit check (fit_check.py, DECISIONS.md F1 row 17) passed.
Selection is a seeded random draw, so it can be reproduced and is not hand-picked.
Writes calibration/public/public_messages.jsonl (what raters see) and
calibration/public/selection_log.jsonl (source, original reference, and both texts, for the team only).

Usage: python calibration/scripts/select_public.py enron:task_instruction:15 enron:performance_feedback:20 kaggle:performance_feedback:10
       (rerun with jira:task_instruction:15 once the Jira file is read; existing picks are kept)
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"
OUT_DIR = ROOT / "calibration" / "public"
SEED = 20261018
PREFIX = {"task_instruction": "PUB-TI", "performance_feedback": "PUB-PF"}


def clean_encoding(text: str) -> str:
    """Removes quoted-printable leftovers in some Enron messages (soft line breaks, =20, =09, =3D).
    These are file-encoding artifacts the original reader never saw. No words change."""
    text = re.sub(r"=\r?\n", "", text)
    return text.replace("=20", " ").replace("=09", "\t").replace("=3D", "=")


def load(path):
    return [json.loads(l) for l in path.open(encoding="utf-8")] if path.exists() else []


def main(specs):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    msgs_path, log_path = OUT_DIR / "public_messages.jsonl", OUT_DIR / "selection_log.jsonl"
    log = load(log_path)
    taken = {(r["source_name"], r["message_type"]) for r in log}
    used_ids = {r["cand_id"] for r in log}
    counters = {t: sum(1 for r in log if r["message_type"] == t) for t in PREFIX}

    for spec in specs:
        source, mtype, n = spec.split(":")
        if (source, mtype) in taken:
            print(f"{source} {mtype}: already selected, kept as is")
            continue
        screened = load(INTERIM / f"{source}_screened.jsonl")
        eligible = [r for r in screened if r["screen_type"] == mtype and not r["redaction_flags"] and r.get("fit") is True and r["cand_id"] not in used_ids]
        eligible.sort(key=lambda r: r["cand_id"])
        picks = random.Random(f"{SEED}-{source}-{mtype}").sample(eligible, min(int(n), len(eligible)))
        print(f"{source} {mtype}: eligible {len(eligible)}, picked {len(picks)}")
        for r in picks:
            counters[mtype] += 1
            log.append({"msg_id": f"{PREFIX[mtype]}-{counters[mtype]:03d}", "message_type": mtype, "source_name": source,
                        "source": r["source"], "source_ref": r["source_ref"], "cand_id": r["cand_id"],
                        "redacted": clean_encoding(r["redacted"]), "original": r["text"],
                        "encoding_cleaned": clean_encoding(r["redacted"]) != r["redacted"]})

    with log_path.open("w", encoding="utf-8") as f:
        for r in log:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with msgs_path.open("w", encoding="utf-8") as f:
        for r in log:
            f.write(json.dumps({"msg_id": r["msg_id"], "message_type": r["message_type"], "message": r["redacted"]},
                               ensure_ascii=False) + "\n")
    print("total selected:", len(log))


if __name__ == "__main__":
    main(sys.argv[1:])
