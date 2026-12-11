"""Draws the Kaggle Employee Review sample (DECISIONS.md F1 row 14).

Keeps only reviews addressed to the employee ("you"/"your"), because the rubric scores
messages a manager sends to an employee. Draws a seeded random sample of 15 for team review.
These texts were written by crowd workers about an imaginary employee and are always labeled so.

Usage: python calibration/scripts/extract_kaggle.py
"""
import csv
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "raw" / "kaggle_employee_review" / "kaggle_employee_review" / "employee_review_mturk_dataset_v10_kaggle.csv"
OUT = ROOT / "data" / "interim" / "kaggle_candidates.jsonl"
SECOND_PERSON = re.compile(r"\b(you|your)\b", re.I)


def main(sample_size: int = 15, seed: int = 20261017):
    rows = list(csv.DictReader(SRC.open(encoding="utf-8-sig", errors="replace")))
    pool = [r for r in rows if SECOND_PERSON.search(r["feedback"])]
    sample = random.Random(seed).sample(pool, min(sample_size, len(pool)))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for r in sample:
            f.write(json.dumps({"source": "kaggle_employee_review (crowd-written)", "source_ref": f"{SRC.name} id={r['id']}",
                                "subject": "", "message_type_guess": "performance_feedback", "text": r["feedback"].strip(),
                                "n_words": len(r["feedback"].split()), "nine_box_category": r["nine_box_category"]},
                               ensure_ascii=False) + "\n")
    print(f"rows {len(rows)}, second person {len(pool)}, sampled {len(sample)}")


if __name__ == "__main__":
    main()
