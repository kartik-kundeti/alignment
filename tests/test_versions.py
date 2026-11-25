"""Message Coach guided flow: versions, suggested values and refine-in-chat (DECISIONS.md H1 row 15). No API key needed."""
import json
from types import SimpleNamespace as NS

import pytest

import app.tool1.refine as refine_mod
import app.tool1.versions as v
from app.tool1.versions import fill, split_focus, suggestions, unmarked_facts


def test_suggested_values_are_parsed_and_filled():
    t = "Send it by [[Friday 5pm|deadline]] in [[a one-page summary|format]]."
    assert fill(t) == "Send it by Friday 5pm in a one-page summary."
    assert suggestions(t) == [{"value": "Friday 5pm", "label": "deadline"}, {"value": "a one-page summary", "label": "format"}]


def test_unmarked_invented_details_are_caught():
    draft = "can you check the vendor stuff before the mtg"
    assert unmarked_facts(draft, "Check it by [[Thursday 2pm|deadline]].") == []
    assert set(unmarked_facts(draft, "Check it by Thursday 2pm.")) >= {"Thursday"}


def test_two_versions_cover_every_chosen_dimension():
    focus = ["D1_outcome_specificity", "D2_time_frame", "D3_rationale"]
    plans = split_focus(focus)
    assert len(plans) == 2 and {d for _, dims, _ in plans for d in dims} == set(focus)
    assert plans[0][2] != plans[1][2]                 # different styles
    assert len(split_focus(["D2_time_frame"])) == 2 and len(split_focus([])) == 2


class FakeLLM:
    """Plays the rewriter: first reply states an invented time as fact, second marks it."""

    def __init__(self, replies):
        self.replies, self.asks = list(replies), []
        self.settings = NS(model="t")

    def complete(self, instructions, text, json_output=False):
        self.asks.append(text)
        return json.dumps(self.replies.pop(0))


def judge_result(label="good"):
    return NS(message_type="task_instruction", dimensions={"D2_time_frame": {"status": "scored", "score": 2, "note": "n", "evidence": []}},
              label=label, abstain=False)


def test_a_version_with_an_unmarked_fact_is_sent_back(monkeypatch):
    monkeypatch.setattr(v, "judge", lambda text, t, llm=None: judge_result())
    class Rewriter(FakeLLM):     # the two versions run in parallel, so the reply depends on the request, not the order
        def complete(self, instructions, text, json_output=False):
            self.asks.append(text)
            marked = "as if they were known" in text
            return json.dumps({"text": "Please send it by [[Thursday 2pm|deadline]]." if marked else "Please send it by Thursday 2pm.", "changes": []})
    llm = Rewriter([])
    out = v.versions("Please send it soon.", judge_result("needs_work"), ["D2_time_frame"], llm=llm)
    assert all(o["text"].count("[[") == 1 and not o["warnings"] for o in out)
    assert any("as if they were known" in a for a in llm.asks)


def test_refine_always_rescores_an_edit(monkeypatch):
    scored = []
    monkeypatch.setattr(refine_mod, "judge", lambda text, t, llm=None: scored.append(text) or NS(**{
        "message_type": t, "rubric_id": "r", "in_scope": True, "abstain": False, "abstain_reason": None,
        "dimensions": {"D2_time_frame": {"status": "scored", "score": 5, "note": "n", "evidence": []}}, "label": "good",
        "model_label": "good", "confidence_level": "high", "confidence_note": "", "warnings": [], "raw": {}, "revision_template": None}))
    monkeypatch.setattr(refine_mod, "_plain", lambda j: dict(vars(j)))

    class Model(FakeLLM):
        def __init__(self):
            super().__init__([{"text": "Send it by Thursday noon.", "summary": "Added the deadline."}])
            calls = [[NS(type="function_call", name="edit_message", arguments=json.dumps({"instruction": "deadline is Thursday noon"}), call_id="1")],
                     [NS(type="function_call", name="reply", arguments=json.dumps({"message": "Added it."}), call_id="2")]]
            self.client = NS(responses=NS(create=lambda **kw: NS(output=calls.pop(0), output_text="")))

    state = {"message_type": "task_instruction", "text": "Send it by [[Friday 5pm|deadline]].", "judge": None, "history": []}
    out = refine_mod.refine(state, "the deadline is Thursday noon", llm=Model())
    assert out["text"] == "Send it by Thursday noon." and out["reply"] == "Added it."
    assert scored == ["Send it by Thursday noon."]          # the model never called score, the server did
    assert out["suggestions"] == [] and len(out["history"]) == 2


def test_start_detects_type_and_skips_other_messages(monkeypatch):
    import app.tool1.quick as quick

    class Detector:
        settings = NS(model="t")

        def __init__(self, reply):
            self.reply = reply

        def complete(self, instructions, text, json_output=False):
            return json.dumps(self.reply)

    out = quick.start("Team lunch is moved to Friday!", llm=Detector({"type": "other", "reader": None}))
    assert out["type"] == "other" and "versions" not in out
    assert quick.detect("x", Detector({"type": "weird", "reader": "  Marcus "})) == {"type": "other", "reader": "Marcus"}

    monkeypatch.setattr(quick, "judge", lambda d, t, llm=None: NS(abstain=False, abstain_reason=None, label="needs_work",
        dimensions={"D4_how_to": {"status": "not_assessable", "score": None, "note": "", "evidence": []},
                    "D2_time_frame": {"status": "scored", "score": 2, "note": "", "evidence": []}}))
    monkeypatch.setattr(quick, "_plain", lambda j: dict(vars(j)))
    monkeypatch.setattr(quick, "versions", lambda *a, **k: [{"text": "a", "judge": NS(label="borderline")}, {"text": "b", "judge": NS(label="good")}])
    out = quick.start("can you send the report", llm=Detector({"type": "task_instruction", "reader": "Priya"}))
    assert [v["text"] for v in out["versions"]] == ["b", "a"]        # better version first
    assert out["ask_new_task"] and out["focus"] == ["D2_time_frame"] and out["reader"] == "Priya"


def test_team_focus_guides_writing_but_never_reaches_the_judge(monkeypatch):
    """A team focus area carried over from Team Diagnostic (H1 row 18) goes to the writer only."""
    judged = []
    monkeypatch.setattr(v, "judge", lambda text, t, llm=None: judged.append(text) or judge_result())

    class Writer(FakeLLM):
        def complete(self, instructions, text, json_output=False):
            self.asks.append(text)
            return json.dumps({"text": "Thanks for rebuilding the release checklist.", "changes": []})

    llm = Writer([])
    tf = {"team": "Engineering Platform", "area": "Recognition for good work", "habits": ["Praise the specific work, not the person"]}
    v.versions("good job", judge_result("needs_work"), ["D2_time_frame"], llm=llm, team_focus=tf)
    sent = [json.loads(a.split("\n", 1)[1]) for a in llm.asks]
    assert all(s["team_focus"] == {"area": tf["area"], "habits": tf["habits"]} for s in sent)
    assert all("Engineering Platform" not in a for a in llm.asks)        # the team name is not needed to write
    assert all("Recognition" not in t for t in judged)                     # the judge only sees the message
    llm2 = Writer([])
    v.versions("good job", judge_result("needs_work"), ["D2_time_frame"], llm=llm2)
    assert all("team_focus" not in a for a in llm2.asks)
