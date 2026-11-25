"""Plain AI vs CommsAlign Message Coach: a small fair comparison for the "Why not ChatGPT?" slide.

Design (agreed with the user, option B):
- 10 NEW vague drafts (5 task instructions, 5 performance feedback), generated from scenario prompts that never
  mention the rubric. Not used in calibration or the accuracy set.
- Both sides use the SAME model (GPT-5.4 through the GW API), so any difference comes from the product's design,
  not from a stronger model.
    Plain AI: one call, prompt "Improve this message so it's clearer." with the draft. Nothing else.
    CommsAlign: Message Coach as it runs today (app.tool1.quick.start), the version it shows first. Its suggested
    values are accepted as written, as if the manager clicked through; they are counted separately because they
    are marked for the manager to confirm.
- Automatic measures: invented details (numbers, dates, days, times not in the draft and, for CommsAlign, not marked
  as suggestions), new capitalised names (flagged for a person to confirm), and the frozen judge's scores.
- Blind reader check: 3 raters, the 10 pairs in random left/right order without labels, "Which would you rather
  receive?" The key that unblinds the pairs stays in this folder and is not given to raters.

Usage (from the alignment folder, with the GW settings in .env):
  python eval/plain_ai_comparison.py generate
  python eval/plain_ai_comparison.py run
  python eval/plain_ai_comparison.py workbooks
  python eval/plain_ai_comparison.py report      # after the raters return their workbooks
"""
from __future__ import annotations

import json
import random
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.tool1.judge import judge  # noqa: E402
from app.tool1.llm import LLM  # noqa: E402
from app.tool1.quick import start  # noqa: E402
from app.tool1.versions import fill, suggestions, unmarked_facts  # noqa: E402

OUT = ROOT / "eval" / "plain_ai_comparison"
SEED = 20261123
RATERS = ["A", "B", "C"]
PLAIN_PROMPT = ("Improve this message so it's clearer. Return only the improved message, with no introduction, "
                "options or formatting.")
# v1 of the plain prompt (without the second sentence) returned chatbot extras ("Sure, here's a clearer version",
# "If you want, I can...", bold text) that told readers which side was plain AI. Changed 2026-11-23 so readers
# compare the messages alone, as a manager would copy and send them.

# Scenario factors for the drafts (assumptions chosen for variety; the prompt never mentions the rubric).
WORKPLACES = ["regional bank operations team", "hospital billing office (no patient details)", "warehouse",
              "customer support center", "software team", "retail store", "accounting team", "marketing agency",
              "manufacturing plant", "HR operations team"]
SENDERS = ["team lead", "shift supervisor", "department manager", "project manager", "store manager"]
CHANNELS = ["email", "Teams or Slack chat message"]
HABITS = ["types fast with abbreviations", "is very terse", "writes casually", "writes in a neutral, ordinary way"]
STATES = ["is rushed and writing between meetings", "is covering for another manager this week",
          "is in a good mood", "has a lot on their plate today"]
WORK_ITEMS = ["a report", "a customer call", "a spreadsheet", "a shift they ran", "a client email they sent",
              "a presentation draft"]
WORK_QUALITY = ["went well", "had a few problems", "was mixed"]

GEN_SYSTEM = ("You write realistic workplace messages for a research dataset. Write exactly what the described person "
              "would send, in their own voice and habits. Do not make it a model example of good communication. Use "
              "made-up first names only, no real people, phone numbers or email addresses. Return one JSON object "
              "with a single key \"message\".")

NAME = re.compile(r"\b[A-Z][a-z]{2,}\b")
COMMON = {"The", "This", "That", "Thanks", "Thank", "Please", "Hi", "Hey", "Hello", "Can", "Could", "Would", "Let",
          "Also", "And", "But", "If", "When", "Once", "Before", "After", "Next", "For", "Our", "Your", "You", "We",
          "It", "Its", "Great", "Good", "Nice", "Just", "Quick", "Here", "There", "What", "Why", "How", "Best",
          "Regards", "Cheers", "So", "Overall", "Keep", "Send", "Make", "Use", "Start", "Note", "Today", "Tomorrow",
          "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "Since", "Going", "Looking",
          "Happy", "Sure", "Okay", "Yes", "Let's", "Appreciate", "Really", "One", "Two", "Three", "First", "Then"}


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.open(encoding="utf-8")] if path.exists() else []


def _core(token: str) -> str:
    """'2:00', '2 pm', '2pm' -> '2'; days keep their name. So a reformatted time is not counted as new."""
    t = token.lower().strip()
    m = re.match(r"(\d+)(?::00)?", t)
    return m.group(1) if m else t


def invented(original: str, flagged: list[str]) -> list[str]:
    """Flagged details whose core value (hour, number or day) does not appear anywhere in the original draft."""
    have = {_core(m.group(0)) for m in re.finditer(r"\b\d+(?::\d\d)?|\b\w+day\b", original.lower())}
    return [f for f in flagged if _core(f) not in have]


def new_names(original: str, text: str) -> list[str]:
    """Capitalised words in text that are not in the original: possible invented names. A person confirms."""
    have = set(NAME.findall(original))
    return sorted({w for w in NAME.findall(text) if w not in have and w not in COMMON})


def generate():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    llm = LLM()
    rows = []
    for mtype, prefix in (("task_instruction", "CMP-TI"), ("performance_feedback", "CMP-PF")):
        for i in range(1, 6):
            s = {"workplace": rng.choice(WORKPLACES), "sender": rng.choice(SENDERS), "channel": rng.choice(CHANNELS),
                 "habit": rng.choice(HABITS), "state": rng.choice(STATES)}
            who = f"A {s['sender']} at a {s['workplace']} who {s['habit']} and {s['state']}."
            if mtype == "task_instruction":
                what = f"They are sending a {s['channel']} to one employee asking them to do a piece of work."
            else:
                s["work_item"], s["work_quality"] = rng.choice(WORK_ITEMS), rng.choice(WORK_QUALITY)
                what = (f"They are sending a {s['channel']} to one employee about {s['work_item']} the employee did, "
                        f"which {s['work_quality']}.")
            prompt = f"{who}\n{what}\nWrite the message as one JSON object with the key \"message\"."
            msg = json.loads(llm.complete(GEN_SYSTEM, prompt, json_output=True))["message"].strip()
            rows.append({"id": f"{prefix}-{i:02d}", "message_type": mtype, "draft": msg, "scenario": s, "prompt": prompt})
            print(rows[-1]["id"], "generated", flush=True)
    with (OUT / "drafts.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (OUT / "generation_log.json").write_text(json.dumps(
        {"date": date.today().isoformat(), "model": llm.settings.model, "seed": SEED, "system_prompt": GEN_SYSTEM,
         "factors": {"workplaces": WORKPLACES, "senders": SENDERS, "channels": CHANNELS, "habits": HABITS,
                     "states": STATES, "work_items": WORK_ITEMS, "work_quality": WORK_QUALITY},
         "note": "New drafts for this comparison only. Not in the calibration or accuracy sets."}, indent=2),
        encoding="utf-8")


def _mean(j) -> float | None:
    s = [d["score"] for d in j.dimensions.values() if d["status"] == "scored" and d["score"] is not None]
    return round(sum(s) / len(s), 2) if s else None


def run():
    drafts = _jsonl(OUT / "drafts.jsonl")
    done = {r["id"] for r in _jsonl(OUT / "results.jsonl")}
    llm = LLM()
    with (OUT / "results.jsonl").open("a", encoding="utf-8") as f:
        for d in drafts:
            if d["id"] in done:
                continue
            t = d["message_type"]
            plain = llm.complete("You are a helpful assistant.", f"{PLAIN_PROMPT}\n\n{d['draft']}").strip()
            coach = start(d["draft"], message_type=t, llm=llm)
            v = coach["versions"][0]
            marked = v["text"]
            ours = fill(marked)
            j_draft = judge(d["draft"], t, llm=llm)
            j_plain = judge(plain, t, llm=llm)
            j_ours = judge(ours, t, llm=llm)
            rec = {
                "id": d["id"], "message_type": t, "draft": d["draft"],
                "plain_ai": plain, "commsalign_marked": marked, "commsalign": ours,
                "plain_invented_details": unmarked_facts(d["draft"], plain),
                "commsalign_unmarked_details": unmarked_facts(d["draft"], marked),
                "commsalign_suggestions": suggestions(marked),
                "plain_new_names": new_names(d["draft"], plain),
                "commsalign_new_names": new_names(d["draft"], ours),
                "judge_draft": {"label": j_draft.label, "mean": _mean(j_draft)},
                "judge_plain": {"label": j_plain.label, "mean": _mean(j_plain)},
                "judge_commsalign": {"label": j_ours.label, "mean": _mean(j_ours)},
                "words": {"draft": len(d["draft"].split()), "plain": len(plain.split()), "commsalign": len(ours.split())},
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            print(d["id"], "plain", rec["judge_plain"], "ours", rec["judge_commsalign"], flush=True)


def rerun_plain():
    """Re-runs only the plain AI side with the current PLAIN_PROMPT and rescores it. CommsAlign outputs are kept."""
    rows = _jsonl(OUT / "results.jsonl")
    backup = OUT / "results_v1_plain_prompt.jsonl"
    if not backup.exists():  # keep the first run's plain answers once; never overwrite them on a rerun
        backup.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    llm = LLM()
    for r in rows:
        plain = llm.complete("You are a helpful assistant.", f"{PLAIN_PROMPT}\n\n{r['draft']}").strip()
        plain = plain.replace("**", "")
        j = judge(plain, r["message_type"], llm=llm)
        r.update({"plain_ai": plain, "plain_invented_details": unmarked_facts(r["draft"], plain),
                  "plain_new_names": new_names(r["draft"], plain), "judge_plain": {"label": j.label, "mean": _mean(j)}})
        r["words"]["plain"] = len(plain.split())
        print(r["id"], "plain", r["judge_plain"], flush=True)
    with (OUT / "results.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


TELLS = re.compile(r"here[’']s|if you want|i can also|\*\*|^-{3,}|^#|version:|more polished|more concise", re.I | re.M)


def check_tells():
    """Lists any chatbot wrapper or formatting left on either side, so the blind check stays blind."""
    found = 0
    for r in _jsonl(OUT / "results.jsonl"):
        for side in ("plain_ai", "commsalign"):
            hits = [m.group(0) for m in TELLS.finditer(r[side])]
            if hits:
                found += 1
                print(r["id"], side, hits)
    print("tells found:", found)


def workbooks():
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    results = _jsonl(OUT / "results.jsonl")
    rng = random.Random(f"{SEED}-sides")
    key = []
    for r in results:
        left_is_plain = rng.random() < 0.5
        key.append({"id": r["id"], "left": "plain_ai" if left_is_plain else "commsalign",
                    "right": "commsalign" if left_is_plain else "plain_ai"})
    with (OUT / "blind_key.json").open("w", encoding="utf-8") as f:
        json.dump(key, f, indent=2)
    by_id = {r["id"]: r for r in results}
    head = PatternFill("solid", fgColor="17233B")
    fillin = PatternFill("solid", fgColor="FFF2CC")
    for rater in RATERS:
        wb = Workbook()
        ws = wb.active
        ws.title = "Instructions"
        lines = ["Which message would you rather receive?",
                 "Each row shows the same original draft rewritten two ways, Left and Right. The order is random.",
                 "Imagine you are the employee receiving it. Pick the one you would rather get. 'No difference' is fine.",
                 "You do not need to be an expert. Work alone and do not compare answers until everyone has finished.",
                 "Yellow cells are for you to fill in."]
        for i, t in enumerate(lines, start=1):
            ws.cell(row=i, column=1, value=t).font = Font(name="Arial", bold=(i == 1), size=13 if i == 1 else 11)
        ws.column_dimensions["A"].width = 110
        s = wb.create_sheet("Rate")
        s.append(["Pair", "Original draft", "Left", "Right", "Which would you rather receive?", "Why (optional)"])
        for c in s[1]:
            c.font = Font(name="Arial", bold=True, color="FFFFFF")
            c.fill = head
        order = list(key)
        random.Random(f"{SEED}-{rater}").shuffle(order)
        for n, k in enumerate(order, start=1):
            r = by_id[k["id"]]
            s.append([f"P{n:02d}", r["draft"], r[k["left"]], r[k["right"]], None, None])
            s.cell(row=n + 1, column=1).comment = None
        for row in s.iter_rows(min_row=2):
            for c in row:
                c.font = Font(name="Arial")
                c.alignment = Alignment(wrap_text=True, vertical="top")
            row[4].fill = fillin
            row[5].fill = fillin
        dv = DataValidation(type="list", formula1='"Left,Right,No difference"', allow_blank=True)
        s.add_data_validation(dv)
        dv.add(f"E2:E{len(order) + 1}")
        for col, w in zip("ABCDEF", (7, 45, 55, 55, 18, 30)):
            s.column_dimensions[col].width = w
        s.freeze_panes = "B2"
        # pair id -> sample id, kept out of the rater's view: stored in a separate file, not the workbook
        (OUT / f"pair_map_{rater}.json").write_text(json.dumps({f"P{n:02d}": k["id"] for n, k in enumerate(order, 1)}, indent=2),
                                                     encoding="utf-8")
        path = OUT / f"reader_check_rater_{rater}.xlsx"
        wb.save(path)
        print(path)


def _choice(cell) -> str:
    """Reads a typed answer: 'left', 'Right', and misspellings like 'rigth' or 'rigjt' (first letter decides)."""
    s = cell.strip().lower() if isinstance(cell, str) else ""
    if s.startswith("no"):
        return "No difference"
    if s.startswith("l"):
        return "Left"
    if s.startswith("r"):
        return "Right"
    return ""


def per_rater_counts(results, key):
    """Per-reader tallies, including how often the left side was chosen (a check for side bias)."""
    from openpyxl import load_workbook
    import csv
    out = {}
    for rater in RATERS:
        x, c = OUT / f"reader_check_rater_{rater}.xlsx", OUT / f"reader_check_rater_{rater}.csv"
        if x.exists():
            rows = list(load_workbook(x)["Rate"].iter_rows(min_row=2, values_only=True))
        elif c.exists():
            rows = list(csv.reader(c.open(encoding="utf-8-sig", errors="replace", newline="")))[1:]
        else:
            continue
        pmap = json.loads((OUT / f"pair_map_{rater}.json").read_text(encoding="utf-8"))
        n = {"plain_ai": 0, "commsalign": 0, "no_difference": 0, "blank": 0, "left": 0}
        for row in rows:
            if not row or len(row) < 5 or not row[0]:
                continue
            ch = _choice(row[4]).lower()
            k = key[pmap[row[0]]]
            if ch in ("left", "right"):
                n[k[ch]] += 1
                n["left"] += ch == "left"
            elif ch == "no difference":
                n["no_difference"] += 1
            else:
                n["blank"] += 1
        # a rater who returned nothing at all is reported as not taking part
        if n["plain_ai"] + n["commsalign"] + n["no_difference"]:
            out[rater] = n
    return out


def report():
    from openpyxl import load_workbook

    results = {r["id"]: r for r in _jsonl(OUT / "results.jsonl")}
    key = {k["id"]: k for k in json.loads((OUT / "blind_key.json").read_text(encoding="utf-8"))}
    prefs = {"plain_ai": 0, "commsalign": 0, "no_difference": 0, "blank": 0}
    by_type = {"task_instruction": {"plain_ai": 0, "commsalign": 0}, "performance_feedback": {"plain_ai": 0, "commsalign": 0}}
    active = set(per_rater_counts(results, key))   # readers who answered at least one pair
    for rater in RATERS:
        if rater not in active:
            continue
        path = OUT / f"reader_check_rater_{rater}.xlsx"
        csv_path = OUT / f"reader_check_rater_{rater}.csv"   # a rater may return the sheet saved as CSV
        if path.exists():
            rows = list(load_workbook(path)["Rate"].iter_rows(min_row=2, values_only=True))
        elif csv_path.exists():
            import csv
            rows = list(csv.reader(csv_path.open(encoding="utf-8-sig", errors="replace", newline="")))[1:]
        else:
            continue
        pmap = json.loads((OUT / f"pair_map_{rater}.json").read_text(encoding="utf-8"))
        for row in rows:
            if not row or len(row) < 5:
                continue
            pair = row[0]
            choice = _choice(row[4])
            if not pair:
                continue
            k = key[pmap[pair]]
            if choice in ("Left", "Right"):
                side = k[choice.lower()]
                prefs[side] += 1
                by_type[results[pmap[pair]]["message_type"]][side] += 1
            elif choice == "No difference":
                prefs["no_difference"] += 1
            else:
                prefs["blank"] += 1
    per_rater = per_rater_counts(results, key)
    rs = list(results.values())
    lines = ["# Plain AI vs CommsAlign: results", "",
             f"Drafts: {len(rs)} (same model, GPT-5.4, both sides). Plain AI prompt: \"{PLAIN_PROMPT}\"", "",
             "| Measure | Plain AI | CommsAlign |", "|---|---|---|",
             f"| Drafts with a new detail stated as fact (number, day or time not in the draft; reformatted times not counted) | "
             f"{sum(bool(invented(r['draft'], r['plain_invented_details'])) for r in rs)} of {len(rs)} | "
             f"{sum(bool(invented(r['draft'], r['commsalign_unmarked_details'])) for r in rs)} of {len(rs)} |",
             f"| Suggested values marked for the manager to confirm | n/a | "
             f"{sum(len(r['commsalign_suggestions']) for r in rs)} in total |",
             f"| Possible new names (to confirm by hand) | {sum(len(r['plain_new_names']) for r in rs)} | "
             f"{sum(len(r['commsalign_new_names']) for r in rs)} |",
             f"| Judge label Good (draft: {sum(r['judge_draft']['label'] == 'good' for r in rs)}) | "
             f"{sum(r['judge_plain']['label'] == 'good' for r in rs)} of {len(rs)} | "
             f"{sum(r['judge_commsalign']['label'] == 'good' for r in rs)} of {len(rs)} |",
             f"| Mean judge score (draft: {round(sum(r['judge_draft']['mean'] or 0 for r in rs) / len(rs), 2)}) | "
             f"{round(sum(r['judge_plain']['mean'] or 0 for r in rs) / len(rs), 2)} | "
             f"{round(sum(r['judge_commsalign']['mean'] or 0 for r in rs) / len(rs), 2)} |",
             f"| Average length in words (draft: {round(sum(r['words']['draft'] for r in rs) / len(rs))}) | "
             f"{round(sum(r['words']['plain'] for r in rs) / len(rs))} | {round(sum(r['words']['commsalign'] for r in rs) / len(rs))} |",
             f"| Readers would rather receive (blind) | {prefs['plain_ai']} | {prefs['commsalign']} |",
             f"| ... on task instructions | {by_type['task_instruction']['plain_ai']} | {by_type['task_instruction']['commsalign']} |",
             f"| ... on performance feedback | {by_type['performance_feedback']['plain_ai']} | {by_type['performance_feedback']['commsalign']} |",
             "", f"Readers who took part: {len(per_rater)} of {len(RATERS)}. No difference: {prefs['no_difference']}. "
             f"Not answered (among those readers): {prefs['blank']}.", "",
             "| Reader | Chose plain AI | Chose CommsAlign | No difference | Not answered | Chose the left side |",
             "|---|---|---|---|---|---|"] + [
             f"| {k} | {v['plain_ai']} | {v['commsalign']} | {v['no_difference']} | {v['blank']} | {v['left']} |"
             for k, v in per_rater.items()] + ["",
             f"Limits: 10 drafts and {len(per_rater)} non-expert readers; the judge is CommsAlign's own; invented details are detected by "
             "pattern and names need a manual check; CommsAlign's suggested values were accepted as written; typed answers were read by first letter (two misspelled 'right' answers counted as Right)."]
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    {"generate": generate, "run": run, "rerun_plain": rerun_plain, "check_tells": check_tells,
     "workbooks": workbooks, "report": report}[sys.argv[1]]()
