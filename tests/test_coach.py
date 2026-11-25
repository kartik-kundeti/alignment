"""Message Coach agent checks with a scripted model, no API key needed (DECISIONS.md H1 row 13)."""
import json
from types import SimpleNamespace as NS

import pytest

import app.tool1.coach as coach
from app.tool1.coach import MAX_QUESTIONS, MAX_REWRITES, Coach, answer, new_state
from app.tool1.rewriter import RewriteResult


def judge_result(label, abstain=False):
    dims = {"D1_outcome_specificity": {"status": "scored", "evidence": ["x"], "note": "n", "score": 5 if label == "good" else 2}}
    return NS(**{"message_type": "task_instruction", "rubric_id": "r", "in_scope": True, "abstain": abstain,
                 "abstain_reason": "too short" if abstain else None, "dimensions": dims, "label": None if abstain else label,
                 "model_label": label, "confidence_level": "high", "confidence_note": "", "warnings": [], "raw": {},
                 "revision_template": None})


@pytest.fixture
def fakes(monkeypatch):
    """Scripted judge labels and rewrites; records the keep list the rewriter receives."""
    calls = {"judge": [], "rewrite": [], "labels": [], "rewrites": []}

    def fake_judge(text, message_type, llm=None):
        calls["judge"].append(text)
        lab = calls["labels"].pop(0) if calls["labels"] else "good"
        r = judge_result(lab)
        return r

    def fake_rewrite(text, result, llm=None, cards=None, keep=None):
        calls["rewrite"].append({"text": text, "keep": keep})
        new = calls["rewrites"].pop(0) if calls["rewrites"] else text
        return RewriteResult(new, [{"dimension": "D1_outcome_specificity", "what": "w", "why": "y", "card_ids": []}], [], [], [], [])

    monkeypatch.setattr(coach, "judge", fake_judge)
    monkeypatch.setattr(coach, "rewrite", fake_rewrite)
    monkeypatch.setattr(coach, "_plain", lambda j: dict(vars(j)))
    monkeypatch.setattr(coach, "_judge_obj", lambda d: NS(**d))
    return calls


def fc(name, args, i=0):
    return NS(type="function_call", name=name, arguments=json.dumps(args), call_id=f"c{i}")


class Model:
    def __init__(self, turns):
        self.turns = list(turns)
        self.settings = NS(model="t")
        self.client = NS(responses=NS(create=lambda **kw: NS(output=self.turns.pop(0) if self.turns else [fc("finish", {"summary": "done"})])))


def test_good_draft_is_scored_first_and_finishes(fakes):
    fakes["labels"] = ["good"]
    s = Coach(llm=Model([[fc("finish", {"summary": "Ready."})]])).run(new_state("Clear message.", "task_instruction"))
    assert s["done"] and s["steps"][0]["action"] == "scored" and len(fakes["judge"]) == 1


def test_rewrite_ask_answer_score_and_answers_are_kept(fakes):
    fakes["labels"] = ["needs_work", "good"]
    fakes["rewrites"] = ["Send the report by [due date?] in [format?]."]
    m = Model([[fc("rewrite_message", {})],
               [fc("ask_writer", {"questions": [{"placeholder": "[due date?]", "question": "When?"},
                                                {"placeholder": "[not in text?]", "question": "Ignored?"}]})]])
    c = Coach(llm=m)
    s = c.run(new_state("Send the report.", "task_instruction"))
    assert not s["done"] and [q["placeholder"] for q in s["questions"]] == ["[due date?]"]   # invented placeholder dropped
    s = answer(s, {"[due date?]": "Friday 3pm"})
    assert s["text"] == "Send the report by Friday 3pm in [format?]." and s["answers"] == ["Friday 3pm"]
    m.turns = [[fc("score_message", {})], [fc("rewrite_message", {})]]   # a new version must be scored before a rewrite
    fakes["labels"] = ["needs_work"]
    fakes["rewrites"] = ["Send the report in PDF."]          # this rewrite loses the writer's answer
    s = c.run(s)
    assert fakes["rewrite"][-1]["keep"] == ["Friday 3pm"]
    assert "Friday 3pm" in s["text"]                           # the losing rewrite was discarded
    assert any("dropped a detail" in st["summary"] for st in s["steps"])


def test_limits_hold_whatever_the_model_asks(fakes):
    fakes["labels"] = ["needs_work"] * 10
    fakes["rewrites"] = [f"v{i} [a?] [b?] [c?] [d?] [e?]" for i in range(10)]
    turns = [[fc(n, {}, i)] for i in range(MAX_REWRITES + 3) for n in ("rewrite_message", "score_message")]
    s = Coach(llm=Model(turns)).run(new_state("Do it.", "task_instruction"))
    assert s["rewrites"] == MAX_REWRITES
    m = Model([[fc("ask_writer", {"questions": [{"placeholder": p, "question": "q"} for p in ["[a?]", "[b?]", "[c?]", "[d?]", "[e?]"]]})]])
    s2 = Coach(llm=m).run(dict(s, done=False))
    assert len(s2["questions"]) == MAX_QUESTIONS


def test_cannot_finish_on_an_unscored_version(fakes):
    fakes["labels"] = ["needs_work", "borderline"]
    fakes["rewrites"] = ["Better text."]
    m = Model([[fc("rewrite_message", {})], [fc("finish", {"summary": "early"})], [fc("score_message", {})], [fc("finish", {"summary": "ok"})]])
    s = Coach(llm=m).run(new_state("Do it.", "task_instruction"))
    assert s["done"] and s["latest"]["label"] == "borderline" and len(fakes["judge"]) == 2


def test_abstain_stops_at_once(fakes, monkeypatch):
    monkeypatch.setattr(coach, "judge", lambda *a, **k: judge_result(None, abstain=True))
    s = Coach(llm=Model([])).run(new_state("hi", "task_instruction"))
    assert s["done"] and "not scored" in s["summary"]


def test_stream_sends_steps_then_the_final_state(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.main import app

    class FakeCoach:
        def __init__(self, emit=None, llm=None):
            self.emit = emit

        def run(self, state):
            self.emit({"type": "working", "text": "Scoring your draft…"})
            step = {"action": "scored", "summary": "Scored your draft: Good.", "label": "good"}
            self.emit({"type": "step", "step": step})
            return dict(state, steps=[step], done=True, summary="Ready.")

    monkeypatch.setattr(coach, "Coach", FakeCoach)
    r = TestClient(app).post("/api/tool1/coach/stream", json={"draft": "Send the deck by Friday.", "message_type": "task_instruction"})
    lines = [json.loads(x) for x in r.text.splitlines() if x.strip()]
    assert [e["type"] for e in lines] == ["working", "step", "state"]
    assert lines[-1]["state"]["done"] and lines[-1]["state"]["summary"] == "Ready."
    assert TestClient(app).post("/api/tool1/coach/stream", json={"state": {"message_type": "x", "text": "a"}}).status_code == 400
