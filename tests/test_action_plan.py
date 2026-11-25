"""Action plan checks that need no model key (DECISIONS.md H1 row 10)."""
import json
import re

import pytest

from app.agent.action_plan import (FIVE_SIGNS, MAX_IDEA_WORDS, STEPS, _fix, _library, build, check_ideas,
                                   gallup_item_questions, ideas)
from backend.main import survey_view


@pytest.fixture(scope="module")
def view():
    return survey_view()


def _gallup_text(doc_ids):
    lib = _library()
    return re.sub(r"\s+", " ", _fix(" ".join(p["text"] for p in lib.values() if p["doc_id"] in doc_ids)))


def test_gallup_steps_signs_and_item_questions_are_word_for_word():
    g = _gallup_text({"G03", "G04"})
    for s in STEPS:
        for line in [s["title"].replace("Gallup Q12", "Gallup Q12"), s["instruction"], *s["questions"]]:
            assert re.sub(r"\s+", " ", line) in g, line
    for sign in FIVE_SIGNS:
        assert sign in g, sign
    for q in ["Q01", "Q02", "Q04", "Q06", "Q07", "Q11"]:
        qs = gallup_item_questions(q)
        assert qs and all(x in g for x in qs), q


def test_every_team_gets_a_consistent_plan(view):
    for t, r in view.teams.items():
        p = build(view, t)
        if r.suppressed:
            assert p["hidden"]
            continue
        assert [c["area_id"] for c in p["candidates"]] == [x.area.item_id for x in r.top]
        assert p["strength"]["area_id"] not in {c["area_id"] for c in p["candidates"]}
        for c in p["candidates"]:
            assert c["habits"] and c["our_question"] and c["gallup_questions"]
            assert c["check_first"] == (c["status"] == "Possible gap")
        assert all(f["id"] and f["citation"] for f in p["follow_up"])


def test_follow_up_lines_point_at_passages_that_say_them(view):
    lib = _library()
    p = build(view, next(t for t, r in view.teams.items() if not r.suppressed))
    for f in p["follow_up"]:
        assert lib[f["id"]]["approved"]


def test_idea_rules(view):
    p = build(view, "SYNTHETIC_Operations_Dispatch")
    c = p["candidates"][0]
    allowed = {x["area_id"]: {"OK-1"} for x in p["candidates"]}
    raw = {"areas": [{"area_id": c["area_id"], "ideas": [
        {"text": "List the three tools each person uses most and where to find them.", "habit": 1, "citations": ["OK-1"]},
        {"text": "word " * (MAX_IDEA_WORDS + 1), "habit": 1, "citations": ["OK-1"]},
        {"text": "Share the tool list weekly.", "habit": 99, "citations": ["OK-1"]},
        {"text": "Share the tool list weekly.", "habit": 1, "citations": ["MADE-UP"]},
        {"text": "Share the tool list weekly, owner: Sam.", "habit": 1, "citations": ["OK-1"]},
        {"text": "Share the tool list weekly, which will improve scores.", "habit": 1, "citations": ["OK-1"]},
    ]}]}
    kept, dropped = check_ideas(raw, p, allowed)
    assert len(kept[c["area_id"]]) == 1 and len(dropped) == 5
    reasons = " ".join(dropped)
    for why in ["longer than", "not linked to a listed habit", "no verified citation", "assigns an owner", "claims an outcome"]:
        assert why in reasons


def test_ideas_use_only_evidence_given_to_the_model(view):
    p = build(view, "SYNTHETIC_Operations_Dispatch")
    sent = {}

    class Fake:
        def complete(self, instructions, text, json_output=False):
            data = json.loads(text.split("json: ", 1)[1])
            sent["areas"] = data["areas"]
            return json.dumps({"areas": [{"area_id": a["area_id"], "ideas": [
                {"text": "Agree one shared place for the key documents.", "habit": 1, "citations": [a["evidence"][0]["id"]]},
                {"text": "Invented source idea.", "habit": 1, "citations": ["NOT-GIVEN"]}]} for a in data["areas"]]})

    out = ideas(p, llm=Fake())
    assert set(out["areas"]) == {c["area_id"] for c in p["candidates"]}
    assert all(len(v) == 1 for v in out["areas"].values())          # the uncited idea is dropped
    given = {e["id"] for a in sent["areas"] for e in a["evidence"]}
    assert set(out["citations"]) <= given


def test_plan_api_and_pdf_escape_user_text():
    from fastapi.testclient import TestClient
    from backend.main import app
    c = TestClient(app)
    assert c.get("/api/plan/team/NOPE").status_code == 404
    rec = {"goal": "<b>bold</b> & ampersand", "item": "x", "actions": [{"action": "a < b", "owner": "", "date": ""}], "checkin": ""}
    r = c.post("/api/plan/team/SYNTHETIC_Operations_Dispatch/pdf", json={"ideas": {}, "record": rec})
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
