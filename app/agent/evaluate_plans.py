"""Live run of the action plan across every team, scored against pass marks set before the run (DECISIONS.md H1 row 10).

Pass marks (team judgment, set 2026-11-13 before any live run):
- every plan builds and is structurally valid
- no idea shown with an unverified citation, a pre-filled owner or an outcome claim (enforced by check_ideas)
- at least 90 percent of the ideas the model writes pass the rules on the first or second try
- every candidate area ends with at least one idea
Writes output/plan_eval.json for the human review (docs/action_plan_review_checklist.md).

Run:  .venv/Scripts/python -m app.agent.evaluate_plans
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from app.agent.action_plan import build, ideas
from backend.main import survey_view

ROOT = Path(__file__).resolve().parents[2]
PASS_IDEA_RATE = 0.90


def main():
    view = survey_view()
    out, written, kept_n, empty_areas, failures = [], 0, 0, [], []
    for t, r in sorted(view.teams.items()):
        start = time.time()
        try:
            plan = build(view, t)
            if plan.get("hidden"):
                out.append({"team": t, "hidden": True})
                continue
            res = ideas(plan)
        except Exception as exc:
            failures.append(f"{t}: {exc}")
            print(f"FAIL  {t}: {exc}", flush=True)
            continue
        k = sum(len(v) for v in res["areas"].values())
        written += k + len(res["dropped"])
        kept_n += k
        for c in plan["candidates"]:
            if not res["areas"].get(c["area_id"]):
                empty_areas.append(f"{plan['team']}: {c['area']}")
        out.append({"team": plan["team"], "candidates": [c["area"] for c in plan["candidates"]],
                    "ideas": res["areas"], "dropped": res["dropped"], "citations": res["citations"],
                    "seconds": round(time.time() - start, 1)})
        print(f"{plan['team']:<34} {len(plan['candidates'])} areas  {k} ideas kept  {len(res['dropped'])} dropped", flush=True)

    rate = kept_n / written if written else 1.0
    summary = {
        "plans_built": len(out) - len([o for o in out if o.get("hidden")]), "build_failures": failures,
        "ideas_written": written, "ideas_kept": kept_n, "pass_rate": round(rate, 3),
        "areas_without_an_idea": empty_areas,
        "pass": not failures and rate >= PASS_IDEA_RATE and not empty_areas,
    }
    (ROOT / "output").mkdir(exist_ok=True)
    (ROOT / "output" / "plan_eval.json").write_text(json.dumps({"summary": summary, "plans": out}, indent=2, ensure_ascii=False),
                                                    encoding="utf-8")
    print("\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
