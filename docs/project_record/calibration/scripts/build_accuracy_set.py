"""Builds the accuracy set: 30 fresh messages per type, split into batch 1 and batch 2, in ONE workbook per rater.

- Generated half: calibration/accuracy/generated/generated_messages.jsonl (generate_messages.py, new seed, prefix ACCG).
- Public half: a seeded random draw from candidates that passed the type screen, redaction checks, and fit check,
  excluding every message already used in the calibration set. Task: Enron and Jira. Feedback: Enron and Kaggle.
- Batch 1 holds 5 generated + 5 public per type (20 messages). Batch 2 holds the other 40.
- Each rater workbook keeps generated and public messages on separate sheets, and batch 1 and batch 2 apart.
  Raters never see a message's source. Messages appear in a different seeded order for each rater.

Usage: python calibration/scripts/build_accuracy_set.py [--raters A B C D]
"""
import argparse
import json
import random
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_workbooks import EXAMPLES, FONT, INPUT_FILL, rating_sheet, reference_sheet  # noqa: E402
from select_public import clean_encoding  # noqa: E402
from tool1.rubrics import PERFORMANCE_FEEDBACK, TASK_INSTRUCTION  # noqa: E402

ACC = ROOT / "calibration" / "accuracy"
INTERIM = ROOT / "data" / "interim"
SEED = 20261021
PUBLIC_PLAN = {"task_instruction": [("enron", 8), ("jira", 7)], "performance_feedback": [("enron", 11), ("kaggle", 4)]}
BATCH1_PER_GROUP = 5  # per type, per half (generated or public)
TYPES = {"task_instruction": ("Task", TASK_INSTRUCTION), "performance_feedback": ("Feedback", PERFORMANCE_FEEDBACK)}

INSTRUCTIONS = [
    ("What this is", "The accuracy set: fresh messages nobody has rated before. Your independent scores become the answer key for testing the AI judge."),
    ("Batch 1", "Score the four sheets whose names start with 'B1' first (20 messages). Batch 2 ('B2' sheets, 40 messages) comes later."),
    ("1", "Work alone. Do not discuss messages with other raters until everyone has finished the batch."),
    ("2", "Score every dimension using only what the message says (rubric v1.2). The 'Quick reference' sheet describes each level."),
    ("3", "Choose N/A only when the dimension's N/A rule says it does not apply. If it applies but the feature is missing, score 1."),
    ("4", "Put Y in a 'context?' column if knowing the situation would change your score. You still give the score."),
    ("5", "If the message is not the type on its sheet, is generic praise naming no specific work, or is too short to judge, choose a reason in 'Abstain' and leave the scores blank."),
    ("6", "Typos, informal tone, emoji, and length do not raise or lower any score. F5 runs in reverse: 5 means no discouraging wording."),
    ("Yellow cells", "Cells you fill in. The grey row on each sheet is a worked example and is ignored."),
]


def load(path):
    return [json.loads(l) for l in path.open(encoding="utf-8")] if path.exists() else []


def select_public():
    used = {r["cand_id"] for r in load(ROOT / "calibration" / "public" / "selection_log.jsonl")}
    out, n = [], {"task_instruction": 0, "performance_feedback": 0}
    for mtype, plan in PUBLIC_PLAN.items():
        for source, k in plan:
            eligible = [r for r in load(INTERIM / f"{source}_screened.jsonl")
                        if r["screen_type"] == mtype and not r["redaction_flags"] and r.get("fit") is True and r["cand_id"] not in used]
            eligible.sort(key=lambda r: r["cand_id"])
            if len(eligible) < k:
                raise SystemExit(f"Only {len(eligible)} eligible {source} {mtype} messages; need {k}. Screen more first.")
            for r in random.Random(f"{SEED}-{source}-{mtype}").sample(eligible, k):
                n[mtype] += 1
                prefix = "ACCP-TI" if mtype == "task_instruction" else "ACCP-PF"
                out.append({"msg_id": f"{prefix}-{n[mtype]:03d}", "message_type": mtype, "half": "public", "source_name": source,
                            "source": r["source"], "source_ref": r["source_ref"], "cand_id": r["cand_id"],
                            "message": clean_encoding(r["redacted"]), "original": r["text"]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raters", nargs="+", default=["A", "B", "C", "D"])
    args = ap.parse_args()

    gen = [{**m, "half": "generated"} for m in load(ACC / "generated" / "generated_messages.jsonl")]
    if len(gen) != 30:
        raise SystemExit(f"Expected 30 generated messages, found {len(gen)}.")
    pub = select_public()

    # Batch assignment: seeded, per type and half.
    allm = []
    for half, msgs in (("generated", gen), ("public", pub)):
        for mtype in TYPES:
            group = sorted([m for m in msgs if m["message_type"] == mtype], key=lambda m: m["msg_id"])
            random.Random(f"{SEED}-batch-{half}-{mtype}").shuffle(group)
            for i, m in enumerate(group):
                allm.append({**m, "batch": 1 if i < BATCH1_PER_GROUP else 2})

    ACC.mkdir(parents=True, exist_ok=True)
    with (ACC / "accuracy_messages.jsonl").open("w", encoding="utf-8") as f:  # team-only log, includes sources
        for m in allm:
            f.write(json.dumps({k: v for k, v in m.items() if k not in ("prompt",)}, ensure_ascii=False) + "\n")

    out_dir = ACC / "rater_workbooks"
    out_dir.mkdir(parents=True, exist_ok=True)
    for rater in args.raters:
        wb = Workbook()
        ws = wb.active
        ws.title = "Instructions"
        ws["A1"] = "Tool 1 accuracy set (rubric v1.2)"
        ws["A1"].font = Font(name=FONT, bold=True, size=14)
        ws["A2"], ws["B2"] = "Rater", rater
        ws["A3"], ws["B3"] = "Rater name (fill in)", None
        ws["B3"].fill = INPUT_FILL
        for r, (a, b) in enumerate(INSTRUCTIONS, start=5):
            ws.cell(row=r, column=1, value=a).font = Font(name=FONT, bold=True)
            c = ws.cell(row=r, column=2, value=b)
            c.font = Font(name=FONT)
            c.alignment = Alignment(wrap_text=True)
        for cell in ("A2", "A3"):
            ws[cell].font = Font(name=FONT, bold=True)
        ws.column_dimensions["A"].width = 18
        ws.column_dimensions["B"].width = 110
        rng = random.Random(f"{SEED}-{rater}")
        for batch in (1, 2):
            for half in ("generated", "public"):
                for mtype, (short, rubric) in TYPES.items():
                    msgs = [{"msg_id": m["msg_id"], "message": m["message"], "message_type": mtype}
                            for m in allm if m["batch"] == batch and m["half"] == half and m["message_type"] == mtype]
                    rng.shuffle(msgs)
                    rating_sheet(wb, f"B{batch} {half.capitalize()} - {short}", rubric, msgs, EXAMPLES[mtype])
        reference_sheet(wb)
        path = out_dir / f"accuracy_rater_{rater}.xlsx"
        wb.save(path)
        print(path)
    counts = {}
    for m in allm:
        k = (m["batch"], m["half"], m["message_type"])
        counts[k] = counts.get(k, 0) + 1
    for k in sorted(counts):
        print(k, counts[k])


if __name__ == "__main__":
    main()
