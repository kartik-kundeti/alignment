"""Finds candidate task instructions and performance feedback in the Enron email archive.

Reads only messages the mailbox owner sent (sent folders), straight from the .tar.gz without
unpacking. Keeps the sender's own text (quoted and forwarded parts removed), short messages
to one or two people, and applies simple keyword rules. The output is a CANDIDATE pool:
the team confirms every message before it enters the calibration set.

Usage: python calibration/scripts/extract_enron.py data/raw/enron/enron_mail_20150507.tar.gz
"""
import email
import json
import random
import re
import sys
import tarfile
from email import policy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "interim" / "enron_candidates.jsonl"

SENT_FOLDERS = re.compile(r"^maildir/[^/]+/(sent|sent_items|_sent_mail)/", re.I)
CUT_MARKERS = re.compile(
    r"(-{3,}\s*Original Message\s*-{3,}|-{5,}\s*Forwarded by|^\s*From:\s.+$|^\s*To:\s.+$|^>.*$)",
    re.I | re.M)

# Keyword rules (team judgment, used only to narrow the pool).
TASK_CUES = re.compile(
    r"\b(please|pls|can you|could you|would you|need you to|i need|make sure|get me|send me|put together|"
    r"take care of|follow up|by (mon|tues|wednes|thurs|fri|satur|sun)day|by (eod|cob|tomorrow|noon))\b", re.I)
FEEDBACK_CUES = re.compile(
    r"\b(good job|great job|nice work|well done|great work|nice job|looks good|looks great|"
    r"thanks for (the|your)|next time|should have|you need to|was missing|is missing|mistake|error|"
    r"not what i|disappointed|impressed)\b", re.I)


def own_text(body: str) -> str:
    m = CUT_MARKERS.search(body)
    text = body[:m.start()] if m else body
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def recipients(msg) -> list[str]:
    out = []
    for field in ("To", "Cc"):
        if msg[field]:
            out += [a.strip() for a in str(msg[field]).replace("\n", " ").split(",") if a.strip()]
    return out


def main(archive: str, per_type_cap: int = 400, seed: int = 20261017):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pool = {"task_instruction": [], "performance_feedback": []}
    seen = set()
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            if not member.isfile() or not SENT_FOLDERS.match(member.name):
                continue
            raw = tar.extractfile(member).read()
            msg = email.message_from_bytes(raw, policy=policy.compat32)
            subject = str(msg["Subject"] or "")
            if subject.lower().startswith(("fw", "fwd")):
                continue
            to = recipients(msg)
            if not 1 <= len(to) <= 2:
                continue
            body = msg.get_payload(decode=False)
            if not isinstance(body, str):
                continue
            text = own_text(body)
            words = len(text.split())
            if not 8 <= words <= 250:
                continue
            key = re.sub(r"\W+", "", text.lower())[:200]
            if key in seen:  # the same message often appears in several folders
                continue
            seen.add(key)
            task, fb = bool(TASK_CUES.search(text)), bool(FEEDBACK_CUES.search(text))
            if task == fb:  # neither cue, or both: too ambiguous for a candidate pool
                continue
            kind = "task_instruction" if task else "performance_feedback"
            pool[kind].append({"source": "enron", "source_ref": member.name, "subject": subject,
                               "message_type_guess": kind, "text": text, "n_words": words,
                               "n_recipients": len(to)})
    rng = random.Random(seed)
    with OUT.open("w", encoding="utf-8") as f:
        for kind, items in pool.items():
            rng.shuffle(items)
            for item in items[:per_type_cap]:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
            print(kind, "matched:", len(items), "kept:", min(len(items), per_type_cap))


if __name__ == "__main__":
    main(sys.argv[1])
