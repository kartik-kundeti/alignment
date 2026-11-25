"""Team Diagnostic agent checks that need no model key: a scripted stand-in plays the model (DECISIONS.md H1)."""
import json
from types import SimpleNamespace as NS

import pytest

from app.agent.data import run_sql
from app.agent.diagnostic_agent import MAX_TOOL_CALLS, DiagnosticAgent
from backend.main import survey_view


def call(name, args, i=0):
    return NS(type="function_call", name=name, arguments=json.dumps(args), call_id=f"c{i}")


class Script:
    """Returns one scripted model turn per request and records what the agent sent."""

    def __init__(self, turns):
        self.turns, self.sent = list(turns), []
        self.settings = NS(model="test")
        self.client = NS(responses=NS(create=self.create))

    def create(self, **kw):
        self.sent.append(kw)
        out = self.turns.pop(0) if self.turns else [call("finish", {"answer": "done", "general_guidance": False})]
        return NS(output=out, output_text="")


@pytest.fixture(scope="module")
def view():
    return survey_view()


def test_sql_is_read_only(view):
    db = view.database()
    assert run_sql(db, "select count(*) from scores")["rows"][0][0] > 0
    for bad in ["delete from scores", "update scores set mean = 5", "select 1; drop table scores",
                "attach database 'x.db' as x", "pragma table_info(scores)", "select * from pragma_table_info('scores')"]:
        assert "error" in run_sql(db, bad), bad
    assert run_sql(db, "select count(*) from scores")["rows"][0][0] > 0


def test_no_individual_data_and_small_groups_have_no_scores(view):
    db = view.database()
    tables = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
    assert tables == {"groups", "scores", "areas"}
    cols = {r[1] for t in tables for r in db.execute(f"pragma table_info({t})")}
    assert not {c for c in cols if "respondent_id" in c or c.startswith("Q0")}
    hidden = [r[0] for r in db.execute("select name from groups where hidden = 1")]
    for name in hidden:
        assert not db.execute("select 1 from scores where name = ?", (name,)).fetchall()


def test_agent_runs_tools_and_keeps_only_retrieved_citations(view):
    llm = Script([
        [call("get_group", {"kind": "team", "name": "Operations Dispatch"}, 1)],
        [call("search_research", {"query": "recognition praise"}, 2)],
        [call("finish", {"answer": "Start with recognition [W05-7]. Also [Z99-1].", "general_guidance": False}, 3)],
    ])
    agent = DiagnosticAgent(view, llm=llm)
    res = agent.ask("What first?")
    assert [s["tool"] for s in res.steps] == ["get_group", "search_research"]
    retrieved = set(agent.retrieved)
    assert all(c["id"] in retrieved for c in res.citations)
    assert "[Z99-1]" not in res.answer and any("Z99-1" in w for w in res.warnings)
    # the tool results really went back to the model
    outputs = [i for i in llm.sent[-1]["input"] if isinstance(i, dict) and i.get("type") == "function_call_output"]
    assert len(outputs) == 2 and "Operations Dispatch" in outputs[0]["output"]


def test_uncited_advice_is_labelled_general_guidance(view):
    llm = Script([[call("finish", {"answer": "You should hold weekly check-ins.", "general_guidance": False})]])
    assert DiagnosticAgent(view, llm=llm).ask("Any tips?").general_guidance


def test_step_limit_forces_an_answer(view):
    llm = Script([[call("list_groups", {}, i)] for i in range(MAX_TOOL_CALLS + 5)])
    res = DiagnosticAgent(view, llm=llm).ask("Loop forever")
    assert len(res.steps) == MAX_TOOL_CALLS
    assert llm.sent[-1]["tool_choice"] == {"type": "function", "name": "finish"}


def test_unknown_group_is_reported_not_invented(view):
    llm = Script([[call("get_group", {"kind": "team", "name": "Nonexistent Team"})]])
    res = DiagnosticAgent(view, llm=llm).ask("How is Nonexistent Team?")
    assert res.steps[0]["summary"] == "not found"


def test_area_research_findings_can_be_cited(view):
    llm = Script([
        [call("get_area_research", {"area": "Recognition for good work"}, 1)],
        [call("finish", {"answer": "The evidence is moderate [PF-F1-c].", "general_guidance": False}, 2)],
    ])
    res = DiagnosticAgent(view, llm=llm).ask("Why is recognition a focus area?")
    assert [c["id"] for c in res.citations] == ["PF-F1-c"] and not res.warnings


def test_out_of_scope_item_and_tool_errors_do_not_crash(view, monkeypatch):
    llm = Script([[call("get_area_research", {"area": "best friend at work"}, 1)]])
    res = DiagnosticAgent(view, llm=llm).ask("Why isn't best friend at work covered?")
    assert res.steps[0]["summary"].endswith("outside the communication scope")
    agent = DiagnosticAgent(view, llm=Script([[call("run_sql", {"query": "select 1"}, 1)]]))
    monkeypatch.setattr(agent, "_call", lambda *a: (_ for _ in ()).throw(RuntimeError("boom")))
    assert agent.ask("x").steps[0]["summary"] == "tool error"
