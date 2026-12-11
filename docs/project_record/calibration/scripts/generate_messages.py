"""Generates the AI-written half of the calibration set (DECISIONS.md F1 rows 8, 10, 13).

The prompts describe a workplace situation and a writer only. They never include rubric text,
dimension names, or quality targets, so the judge is not tested on messages written to match it.
Every scenario is drawn with a fixed seed, and every prompt and reply is logged.

Usage: python calibration/scripts/generate_messages.py [--per-type 30] [--seed 20261017]
"""
import argparse
import json
import random
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tool1.llm import LLM  # noqa: E402

OUT_DIR = ROOT / "calibration" / "generated"

# Scenario factors. All are assumptions chosen for variety, not drawn from published data.
WORKPLACES = [
    "warehouse and distribution center", "hospital billing office (no patient details)", "retail clothing store",
    "customer support call center", "corporate accounting team", "software product team", "marketing agency",
    "auto parts manufacturing plant", "university admissions office", "commercial construction site office",
    "restaurant kitchen", "HR operations team", "B2B sales team", "regional bank branch", "city parks department",
]
SENDERS = ["shift supervisor", "team lead", "department manager", "project manager", "director", "store manager"]
CHANNELS = ["email", "Teams or Slack chat message", "text message"]
SHIFTS = ["day shift", "night shift", "weekend shift", "regular office hours"]
HABITS = [
    "types fast with typos and abbreviations", "writes in all lowercase in chat", "writes formally and politely",
    "tends to ramble and add side comments", "is very terse", "is a non-native English speaker writing clearly but not idiomatically",
    "uses emoji and exclamation marks", "writes in a neutral, ordinary way",
]
STATES = [
    "is rushed and writing between meetings", "is careful and has time to think", "is new to managing people",
    "has managed this team for years", "is frustrated about something unrelated", "is in a good mood",
    "is covering for another manager this week",
]
TASK_RELATIONS = ["a task the employee has done many times", "a task that is new to the employee", "a one-off urgent request", "a routine weekly task"]
WORK_QUALITY = ["went well", "had a few problems", "had serious problems", "was mixed, good in parts and weak in others"]
WORK_ITEMS = [
    "a report", "a slide deck", "a customer call", "an inventory count", "a code change", "a shift they ran",
    "a client email they sent", "a schedule they built", "a spreadsheet model", "a presentation to a client",
]

SYSTEM = (
    "You write realistic workplace messages for a research dataset. Write exactly what the described person "
    "would send, in their own voice and habits. Do not make it a model example of good communication, and do not "
    "make it deliberately bad. Use made-up first names only, no real people, no phone numbers or email addresses. "
    "Return one JSON object with a single key \"message\"."
)


def scenario(rng: random.Random, message_type: str) -> dict:
    s = {
        "workplace": rng.choice(WORKPLACES),
        "sender": rng.choice(SENDERS),
        "channel": rng.choice(CHANNELS),
        "shift": rng.choice(SHIFTS),
        "habit": rng.choice(HABITS),
        "state": rng.choice(STATES),
    }
    if message_type == "task_instruction":
        s["task_relation"] = rng.choice(TASK_RELATIONS)
    else:
        s["work_item"] = rng.choice(WORK_ITEMS)
        s["work_quality"] = rng.choice(WORK_QUALITY)
    return s


def prompt_for(message_type: str, s: dict) -> str:
    who = f"A {s['sender']} at a {s['workplace']} ({s['shift']}) who {s['habit']} and {s['state']}."
    if message_type == "task_instruction":
        what = f"They are sending a {s['channel']} to one employee asking them to do {s['task_relation']}."
    else:
        what = (f"They are sending a {s['channel']} to one employee about {s['work_item']} the employee did, "
                f"which {s['work_quality']}.")
    return f"{who}\n{what}\nWrite the message as one JSON object with the key \"message\"."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-type", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20261017)
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--prefix", default="GEN", help="message id prefix, e.g. ACC for the accuracy set")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "generated_messages.jsonl"
    log_path = out_dir / "generation_log.json"
    rng = random.Random(args.seed)
    llm = LLM()
    done = {json.loads(l)["msg_id"] for l in out_path.open(encoding="utf-8")} if out_path.exists() else set()

    with out_path.open("a", encoding="utf-8") as out:
        for message_type, prefix in (("task_instruction", f"{args.prefix}-TI"), ("performance_feedback", f"{args.prefix}-PF")):
            for i in range(1, args.per_type + 1):
                msg_id = f"{prefix}-{i:03d}"
                s = scenario(rng, message_type)  # drawn even when skipped, so reruns keep the same scenarios
                if msg_id in done:
                    continue
                prompt = prompt_for(message_type, s)
                reply = llm.complete(SYSTEM, prompt, json_output=True)
                message = json.loads(reply)["message"].strip()
                out.write(json.dumps({"msg_id": msg_id, "message_type": message_type, "message": message,
                                      "scenario": s, "prompt": prompt}, ensure_ascii=False) + "\n")
                out.flush()
                print(msg_id, "ok", flush=True)

    log_path.write_text(json.dumps({
        "date": date.today().isoformat(),
        "model": llm.settings.model,
        "reasoning_effort": llm.settings.reasoning_effort,
        "seed": args.seed,
        "per_type": args.per_type,
        "system_prompt": SYSTEM,
        "factors": {"workplaces": WORKPLACES, "senders": SENDERS, "channels": CHANNELS, "shifts": SHIFTS,
                    "habits": HABITS, "states": STATES, "task_relations": TASK_RELATIONS,
                    "work_quality": WORK_QUALITY, "work_items": WORK_ITEMS},
        "note": "Factor lists and their equal weights are assumptions chosen for variety. No published base rate "
                "of good and poor workplace messages was found. The model has no fixed temperature setting, so "
                "rerunning with the same seed reproduces the scenarios but not the exact wording.",
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
