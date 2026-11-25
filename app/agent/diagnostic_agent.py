"""The Team Diagnostic agent: answers a manager's question from the survey results and the research library.

How it works (DECISIONS.md H1):
1. The question goes to the model with a list of tools it may call.
2. The model asks for a tool; the server runs it and sends the result back. The model decides whether to call
   another tool or to finish. That choice of next step is what makes this an agent rather than a fixed workflow.
3. The model ends by calling `finish` with its answer and the research passages it relied on.
4. The server checks every cited passage against those the search tool actually returned in this conversation.
   Unchecked citations are removed and reported. With no research behind it, advice is labelled as general guidance.

Guardrails that do not depend on the model: the tools only hold team-level results, groups under 4 people have no
scores, SQL is read-only, and the loop stops after a fixed number of tool calls.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from app.agent.data import SCHEMA, SurveyView, run_sql
from app.research.comms_research import area_research
from app.research.search import search
from app.tool1.llm import LLM

MAX_TOOL_CALLS = 8
CITE = r"\[([A-Z][A-Za-z0-9]*-[\w-]+)\]"   # Gallup ids like W17-3, card ids like PF-F1-c
MAX_TURNS = 10

INSTRUCTIONS = f"""You are the CommsAlign assistant inside Team Diagnostic, a decision-support tool for managers.
You answer questions about employee survey results on workplace communication and about what the research says.

Use the tools. Never state a number you did not get from a tool. Prefer get_group for one team or department,
and run_sql for comparisons, rankings or anything across many groups.

{SCHEMA}

Research: two sources. get_area_research returns the team's own research record for one survey area: the
peer-reviewed findings behind it, their settings and limits, the evidence checks and strength label, and the habits.
Always call it first for any question about an area: why it matters, what the evidence is, how strong it is,
or what to do. Report the strength label and any check that failed (for example a contrary finding).
It also covers items that are not focus areas: questions such as "why isn't X an area?" or "why is X not covered?"
must go to get_area_research, and the answer must give the reason it returns (evidence too weak, or outside the
communication scope). Never suggest a different area as a stand-in for one that is not covered.
search_research searches Gallup articles and guides plus the same peer-reviewed findings by keyword.
When you cite a finding, mention its limits if they matter to the manager's question.
Call one of them for any claim about what research or Gallup says, or for any advice. Cite passages by
putting their id in square brackets right after the claim, for example [W17-3]. Only cite ids returned by
search_research in this conversation. If no passage supports the advice, you may still give brief general guidance,
but set general_guidance to true and cite nothing for it.

Rules:
- Results are anonymous and exist only for teams, departments and the company. Never try to identify, guess or
  describe any individual respondent. If asked who said or rated something, explain that results are anonymous
  and only shown for groups of 4 or more.
- Groups marked hidden have fewer than 4 respondents and have no results. Say so; do not estimate them.
- Describe patterns in the scores. Do not claim that one thing causes another.
- The data is {{source}} data. If the data cannot answer the question, say so plainly.
- Answer in plain, short prose a busy manager can act on: lead with the answer, then the supporting numbers, then
  what to do. Use at most about 180 words unless the user asks for more. Round scores to two decimals.
- Formatting: plain sentences in short paragraphs. You may use **bold** for at most two key phrases and lines
  starting with "- " for a short list. No headings or tables.
- Finish by calling finish exactly once."""

TOOLS = [
    {"type": "function", "name": "list_groups", "strict": True,
     "description": "List the company, departments and teams with their size and whether they are hidden (<4 people).",
     "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}},
    {"type": "function", "name": "get_group", "strict": True,
     "description": "Scores per area, the company comparison and the flagged focus areas (with habits and a question "
                    "to ask the team) for one team or department.",
     "parameters": {"type": "object", "properties": {
         "kind": {"type": "string", "enum": ["team", "department"]},
         "name": {"type": "string", "description": "Team or department name, e.g. 'Operations Dispatch' or 'Sales'."}},
         "required": ["kind", "name"], "additionalProperties": False}},
    {"type": "function", "name": "run_sql", "strict": True,
     "description": "Run one read-only SQLite SELECT on the groups, scores and areas tables. Max 100 rows.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}},
                    "required": ["query"], "additionalProperties": False}},
    {"type": "function", "name": "get_area_research", "strict": True,
     "description": "The team's research record for any survey item (e.g. 'Recognition for good work', 'best friend at work' "
                    "or 'Q04'): whether it can be a focus area and why, peer-reviewed findings with ids to cite, setting "
                    "and limits, evidence checks, strength, habits.",
     "parameters": {"type": "object", "properties": {"area": {"type": "string"}},
                    "required": ["area"], "additionalProperties": False}},
    {"type": "function", "name": "search_research", "strict": True,
     "description": "Keyword search of the Gallup library and the team's peer-reviewed evidence cards. Returns passages with ids to cite.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "A few keywords."}},
                    "required": ["query"], "additionalProperties": False}},
    {"type": "function", "name": "finish", "strict": True,
     "description": "Give the final answer to the manager.",
     "parameters": {"type": "object", "properties": {
         "answer": {"type": "string", "description": "The answer, with [passage-id] citations after research claims."},
         "general_guidance": {"type": "boolean", "description": "True if any advice is not backed by a cited passage."}},
         "required": ["answer", "general_guidance"], "additionalProperties": False}},
]


@dataclass
class AgentResult:
    answer: str
    citations: list[dict] = field(default_factory=list)
    general_guidance: bool = False
    steps: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class DiagnosticAgent:
    def __init__(self, view: SurveyView, llm: LLM | None = None):
        self.view, self.llm = view, llm or LLM()
        self.db = view.database()
        self.retrieved: dict[str, dict] = {}

    # ---------- tools ----------
    def _call(self, name: str, args: dict) -> tuple[dict, str]:
        """Runs one tool. Returns the result for the model and a one-line summary for the steps list."""
        if name == "list_groups":
            g = self.view.groups()
            return {"groups": g}, f"{len(g)} groups"
        if name == "get_group":
            found = self.view.find(args["kind"], args["name"])
            if not found:
                return {"error": f"No {args['kind']} named {args['name']!r}. Call list_groups for the names."}, "not found"
            label, r = found
            d = self.view.detail(label, r)
            return d, f"{label}: hidden" if d.get("hidden") else f"{label}: {len(d['areas'])} areas, {len(d['focus_areas'])} focus"
        if name == "run_sql":
            out = run_sql(self.db, args["query"])
            return out, out.get("error") or f"{len(out['rows'])} rows"
        if name == "get_area_research":
            rec = area_research(args["area"])
            for f in rec.get("findings", []):
                self.retrieved[f["id"]] = {"id": f["id"], "citation": f["citation"], "url": None, "page": None,
                                           "section": rec["area"], "text": f"{f['finding']} Limits: {f['limits']}"}
            if "error" in rec:
                return rec, "no record"
            if "evidence_strength" not in rec:
                return rec, f"{rec['area']}: {rec['status']}"
            return rec, f"{rec['area']}: {rec['evidence_strength']}, {len(rec.get('findings', []))} findings"
        if name == "search_research":
            hits = search(args["query"], k=5)
            for h in hits:
                self.retrieved[h["id"]] = h
            slim = [{"id": h["id"], "citation": h["citation"], "section": h["section"], "text": h["text"]} for h in hits]
            return {"passages": slim}, f"{len(hits)} passages" + (f": {', '.join(h['id'] for h in hits)}" if hits else "")
        return {"error": f"Unknown tool {name}"}, "unknown tool"

    # ---------- loop ----------
    def ask(self, question: str, history: list[dict] | None = None, context: str | None = None) -> AgentResult:
        inp: list = []
        for turn in (history or [])[-6:]:
            if turn.get("role") in ("user", "assistant") and turn.get("content"):
                inp.append({"role": turn["role"], "content": str(turn["content"])[:2000]})
        if context:
            inp.append({"role": "developer", "content": f"The manager is currently viewing: {context}."})
        inp.append({"role": "user", "content": question[:2000]})
        steps, calls = [], 0
        instructions = INSTRUCTIONS.replace("{source}", self.view.source)
        for _ in range(MAX_TURNS):
            force = calls >= MAX_TOOL_CALLS
            resp = self.llm.client.responses.create(
                model=self.llm.settings.model, instructions=instructions, input=inp, tools=TOOLS,
                tool_choice={"type": "function", "name": "finish"} if force else "auto",
                reasoning={"effort": "low"})
            fcalls = [o for o in resp.output if o.type == "function_call"]
            if not fcalls:   # the model answered in plain text instead of calling finish
                return self._finish({"answer": resp.output_text, "general_guidance": False}, steps)
            done = next((c for c in fcalls if c.name == "finish"), None)
            if done:
                return self._finish(json.loads(done.arguments or "{}"), steps)
            if force:   # the limit is reached: no more tools run, whatever the model asks for
                break
            inp += resp.output
            for c in fcalls:
                args = json.loads(c.arguments or "{}")
                try:
                    result, summary = self._call(c.name, args)
                except Exception as exc:   # a tool failure goes back to the model as an error, not a crash
                    result, summary = {"error": f"The tool failed: {exc}"}, "tool error"
                calls += 1
                steps.append({"tool": c.name, "input": args, "summary": summary})
                inp.append({"type": "function_call_output", "call_id": c.call_id,
                            "output": json.dumps(result, default=str)[:12000]})
        return AgentResult("I could not finish this answer within the step limit. Try a narrower question.", steps=steps,
                           warnings=["Stopped at the step limit."])

    def _finish(self, args: dict, steps: list[dict]) -> AgentResult:
        """Grounding check: keep only citations of passages this conversation actually retrieved."""
        answer = args.get("answer", "").strip()
        warnings, cited = [], []
        for pid in dict.fromkeys(re.findall(CITE, answer)):
            if pid in self.retrieved:
                cited.append(pid)
            else:
                warnings.append(f"Removed a citation that was not retrieved: {pid}")
                answer = answer.replace(f"[{pid}]", "")
        citations = [{k: self.retrieved[p][k] for k in ("id", "citation", "url", "page", "section", "text")} for p in cited]
        general = bool(args.get("general_guidance")) or (not cited and _gives_advice(answer))
        return AgentResult(re.sub(r"[ \t]+([.,;:])", r"\1", answer), citations, general, steps, warnings)


def _gives_advice(text: str) -> bool:
    return bool(re.search(r"\b(should|try|consider|recommend|start by|make sure|focus on)\b", text, re.I))
