"""Team action plan (DECISIONS.md H1 row 10).

The plan follows Gallup's State of the Team Conversation Outline. Most of it is assembled directly from the data and
the sources, so it is the same every time and can be tested:
- the team's candidate areas, numbers, evidence strength and habits (team research and survey results)
- Gallup's four steps and item questions, word for word with credit (the outline says it may not be altered)
- Gallup's five signs of an effective conversation, and Gallup's follow-up guidance with citations
Only the starter ideas come from the model (`ideas()`), and the server checks each one before it is shown.
The team, not the tool, chooses the item, the actions and the owners: the plan is a draft for that conversation.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from app.agent.data import SurveyView
from app.organizational.themes import FLOOR, MINIMUM
from app.research.comms_research import area_research
from app.research.search import LIBRARY, search

CLOSE_TO_4 = 3.75   # team judgment: "close to 4" for Gallup's look-for-your-4s advice (G02, p. 2)
MAX_IDEA_WORDS = 25
IDEAS_PER_AREA = 2

G03 = "Gallup, State of the Team Conversation Outline"
G04 = "Gallup, Five Signs of an Effective State of the Team Conversation"
G02 = "Gallup, Interpreting Your Engagement Results"

# Gallup's four steps, word for word from the outline (p. 1). Only PDF extraction artifacts are corrected
# ("T eam" to "Team", the superscript in "Q12"); tests check every string against the source passages.
STEPS = [
    {"n": 1, "title": "Identify a Team Performance Goal",
     "instruction": "Collaborate to identify the team's most important performance goal.",
     "questions": ["What are the three to four most important performance goals we face today?",
                   "How would you prioritize these performance goals from most to least important to our team?",
                   "Which performance goal should we focus on as a team?"]},
    {"n": 2, "title": "Analyze Gallup Q12 Survey Results",
     "instruction": "Review your latest Gallup Q12 survey results. Distribute your latest report, and then ask your team the following questions.",
     "questions": ["Do any of the results surprise you?",
                   "What areas of engagement are strong for our team? What are we doing that makes this a strong result?",
                   "What areas of engagement are opportunities for our team? What are we not doing that makes this an opportunity?"]},
    {"n": 3, "title": "Select the Engagement Item to Focus on and Actions to Take",
     "instruction": "Select the most relevant engagement item to focus on, and then brainstorm the actions and owners necessary for improvement.",
     "questions": ["Which engagement item do you think we should focus on to help us reach our performance goal?",
                   "What actions do we need to take to have an effect on this engagement item?",
                   "What three to four immediate actions should we focus on first? Who can take ownership of these actions?"]},
    {"n": 4, "title": "Review and Recalibrate",
     "instruction": "Evaluate progress on the team's goal, and recalibrate as necessary.",
     "questions": ["Did we complete the actions we said we would?", "Did completing them make a difference?"]},
]

FIVE_SIGNS = [
    "The manager approaches the team conversation with a natural curiosity.",
    "Every member of the team is actively involved in the conversation.",
    "The team creates goals and builds a clear plan to enhance engagement and improve performance.",
    "The team takes ownership for its engagement and its State of the Team action plan.",
    "The team does not focus on the engagement score, but rather on how the team can create a more engaging and productive work environment.",
]

# Item headings on page 2 of the outline, used to cut out each item's questions word for word.
ITEM_HEADINGS = {"Q01": "Know What's Expected", "Q02": "Materials and Equipment", "Q03": "Do What I Do Best",
                 "Q04": "Recognition or Praise", "Q05": "Someone Cares About Me", "Q06": "Encourages My Development",
                 "Q07": "Opinions Count", "Q08": "Mission or Purpose", "Q09": "Committed to Quality",
                 "Q10": "Best Friend at Work", "Q11": "Talk About Progress", "Q12": "Learn and Grow"}

# Gallup's follow-up guidance, each line backed by a passage that tests check is in the library.
# "find" is the exact phrase in the source; the passage holding it is looked up at run time, so a library rebuild
# cannot point a line at the wrong passage.
FOLLOW_UP = [
    {"text": "Select two or three key items to work on over the next 12 months.", "doc": "W17",
     "find": "Select two or three key items to work on over the next 12 months."},
    {"text": "Decide what actions need to be taken, assign owners to each task, and set timelines and dates for follow up.",
     "doc": "W17", "find": "set timelines and dates for follow up"},
    {"text": "Once the team agrees on an action, assign an Action Item Leader from the team, who reports to the team monthly or quarterly.",
     "doc": "W29", "find": "AILs are responsible for reporting to the team monthly or quarterly"},
    {"text": "Regularly lead a five- to 10-minute discussion: did we complete the actions we said we would, and did completing them make a difference?",
     "doc": "G03", "find": "Regularly lead a five- to 10-minute discussion"},
]


def _passage_with(doc: str, phrase: str) -> str:
    for pid, p in _library().items():
        if p["doc_id"] == doc and p.get("approved") and phrase in p["text"]:
            return pid
    raise PlanError(f"Source phrase not found in {doc}: {phrase}")

ANONYMITY_NOTE = ("Discuss patterns, never who rated what. Do not ask anyone to explain or reveal their own answers. "
                  "(Team judgment, to protect anonymity in small teams; not from a Gallup source.)")


def _fix(text: str) -> str:
    """Corrects PDF extraction artifacts only: split capitals ('T alk') and the superscript in Q12."""
    text = re.sub(r"\bT (alk|eam|ake)\b", r"T\1", text)
    return text.replace("Q¹²", "Q12").replace("Q 12", "Q12")


def _library() -> dict:
    return {p["id"]: p for p in json.loads(LIBRARY.read_text(encoding="utf-8"))}


def gallup_item_questions(item: str) -> list[str]:
    """Gallup's own discussion questions for one Q12 item, word for word from page 2 of the outline."""
    lib = _library()
    text = _fix(" ".join(p["text"] for k, p in sorted(lib.items(), key=lambda kv: (len(kv[0]), kv[0]))
                         if p["doc_id"] == "G03" and p.get("page") == 2))
    head = f"{item}. {ITEM_HEADINGS[item]}"
    start = text.find(head)
    if start < 0:
        return []
    nxt = re.search(r"Q\d{2}\. ", text[start + len(head):])
    body = text[start + len(head): start + len(head) + nxt.start()] if nxt else text[start + len(head):]
    body = body.replace("XC_Res_SOTOtln_enUS_032723_bk", "")
    return [q.strip() + "?" for q in body.split("?") if q.strip()]


def _cite(pid: str) -> dict:
    p = _library()[pid]
    where = f"p. {p['page']}" if p.get("page") else (p.get("published") or "")
    return {"id": pid, "citation": f"Gallup, {p['title']}" + (f", {where}" if where else ""), "url": p.get("url")}


@dataclass
class PlanError(Exception):
    message: str


def build(view: SurveyView, team_id: str) -> dict:
    """The fixed part of the plan for one team."""
    if team_id not in view.teams:
        raise PlanError("Unknown team")
    r = view.teams[team_id]
    name, dept = view.label(team_id), view.dept_of.get(team_id)
    if r.suppressed:
        return {"team_id": team_id, "team": name, "department": dept, "hidden": True,
                "note": f"This team has fewer than {MINIMUM} respondents, so no results or plan are shown."}

    def area_view(x, why):
        rec = area_research(x.area.item_id)
        status = x.status if x in r.top else None
        return {
            "area_id": x.area.item_id, "area": x.area.plain_label, "why": why,
            "mean": round(x.mean, 2), "company": round(x.mean + x.gap, 2), "diff": round(-x.gap, 2),
            "status": status,
            "check_first": status == "Possible gap",
            "close_to_4": CLOSE_TO_4 <= x.mean < FLOOR,
            "evidence_strength": rec.get("evidence_strength"),
            "habits": list(x.area.plain_habits),
            "our_question": x.area.manager_question,
            "gallup_questions": gallup_item_questions(x.area.item_id),
            "findings": [{"id": f["id"], "citation": f["citation"], "limits": f["limits"]} for f in rec.get("findings", [])],
        }

    candidates = [area_view(x, "focus area") for x in r.top]
    above = sorted((x for x in r.ranked if x.gap < 0), key=lambda x: x.gap)     # gap < 0: above the company average
    others = [x for x in r.ranked if x not in r.top] or list(r.ranked)
    strength = above[0] if above else max(others, key=lambda x: x.mean)
    strength_label = ("Strength to protect: furthest above your company average. Gallup measures strengths against "
                      "its global database, which this tool does not have." if above else
                      "Highest-scoring area that is not a candidate. No area is above your company average.")
    return {
        "team_id": team_id, "team": name, "department": dept, "hidden": False, "respondents": r.respondents,
        "data_source": view.source,
        "candidates": candidates,
        "strength": {"area_id": strength.area.item_id, "area": strength.area.plain_label, "mean": round(strength.mean, 2),
                     "company": round(strength.mean + strength.gap, 2), "diff": round(-strength.gap, 2),
                     "above_company": bool(above), "label": strength_label},
        "all_areas": [{"area_id": x.area.item_id, "area": x.area.plain_label, "mean": round(x.mean, 2)} for x in r.ranked],
        "notes": {
            "comparison": "Gaps are measured against your company average, not Gallup's benchmark database.",
            "possible_gap": "A possible gap may be noise in the scores. Check it with the team before acting on it.",
            "close_to_4": f"Close to 4 (from {CLOSE_TO_4:g}): Gallup suggests looking for your 4s, needs met often but not "
                          "consistently, as places a team might gain most. The 3.75 cut-off is team judgment.",
            "anonymity": ANONYMITY_NOTE,
            "choice": "These areas are candidates, not decisions. Gallup's outline has the team choose the item that best "
                      "serves its performance goal, and the team may choose any area.",
        },
        "steps": [dict(s, citation=f"{G03}, p. 1") for s in STEPS],
        "five_signs": {"signs": FIVE_SIGNS, "citation": f"{G04}, pp. 1-2"},
        "follow_up": [{"text": f["text"], **_cite(_passage_with(f["doc"], f["find"]))} for f in FOLLOW_UP],
        "sources": {"g02": f"{G02}, p. 2", "g03_items": f"{G03}, p. 2"},
    }


# ---------- starter ideas (model) ----------

IDEA_INSTRUCTIONS = f"""You suggest starter ideas for a team's State of the Team conversation. The team will choose
its own actions; your ideas are options to react to.

For each area you receive the team's habits to practise, research findings with their limits, and Gallup passages.
Write exactly {IDEAS_PER_AREA} ideas per area. Each idea must:
- be one observable action the team could do and later check off, in at most {MAX_IDEA_WORDS} words
- put one listed habit into practice (give its number)
- cite at least one of the given finding or passage ids that supports it
- respect the stated limits of the research (for example, praise specific work rather than the person)
- name no person and assign no owner (the team decides owners)
- make no claim that the action will cause a particular score or outcome

Return JSON only: {{"areas": [{{"area_id": "Q04", "ideas": [{{"text": "...", "habit": 1, "citations": ["PF-F1-c"]}}]}}]}}"""

CAUSAL = re.compile(r"\b(will (improve|increase|raise|boost|fix)|guarantee|leads to|causes?)\b", re.I)
OWNER = re.compile(r"\b(owner|assign(ed)? to|responsible:|led by)\b", re.I)


def _evidence_for(c: dict) -> list[dict]:
    """Research the model may cite for one area: the team's findings plus Gallup passages found by search."""
    out = [{"id": f["id"], "source": f["citation"], "limits": f["limits"]} for f in c["findings"]]
    seen = {e["id"] for e in out}
    for q in (f"{c['area']} team actions", f"{c['area']} manager habit"):
        for h in search(q, 4):
            if h["id"] not in seen and h.get("kind", "Gallup") == "Gallup":
                seen.add(h["id"])
                out.append({"id": h["id"], "source": h["citation"], "text": h["text"][:700]})
    return out


def check_ideas(raw: dict, plan: dict, allowed: dict[str, set]) -> tuple[dict, list[str]]:
    """Keeps only ideas that meet every rule; returns the kept ideas by area and the reasons for anything dropped."""
    kept, dropped = {}, []
    by_area = {c["area_id"]: c for c in plan["candidates"]}
    for a in raw.get("areas", []):
        c = by_area.get(a.get("area_id"))
        if not c:
            continue
        for idea in a.get("ideas", []):
            text = str(idea.get("text", "")).strip()
            cites = [x for x in idea.get("citations", []) if x in allowed[c["area_id"]]]
            habit = idea.get("habit")
            why = None
            if not text:
                why = "empty"
            elif len(text.split()) > MAX_IDEA_WORDS:
                why = f"longer than {MAX_IDEA_WORDS} words"
            elif not isinstance(habit, int) or not 1 <= habit <= len(c["habits"]):
                why = "not linked to a listed habit"
            elif not cites:
                why = "no verified citation"
            elif OWNER.search(text):
                why = "assigns an owner"
            elif CAUSAL.search(text):
                why = "claims an outcome"
            if why:
                dropped.append(f"{c['area']}: {why}: {text[:80]}")
                continue
            kept.setdefault(c["area_id"], []).append({"text": text, "habit": c["habits"][habit - 1], "citations": cites})
    return kept, dropped


def ideas(plan: dict, llm=None) -> dict:
    """Starter ideas for each candidate area, checked against the rules above. One retry if an area has none."""
    if plan.get("hidden") or not plan["candidates"]:
        return {"areas": {}, "dropped": [], "citations": {}}
    from app.tool1.llm import LLM
    llm = llm or LLM()
    evidence = {c["area_id"]: _evidence_for(c) for c in plan["candidates"]}
    allowed = {k: {e["id"] for e in v} for k, v in evidence.items()}
    brief = [{"area_id": c["area_id"], "area": c["area"], "habits": {i + 1: h for i, h in enumerate(c["habits"])},
              "status": c["status"], "evidence": evidence[c["area_id"]]} for c in plan["candidates"]]
    kept, dropped = {}, []
    for _ in range(2):
        missing = [b for b in brief if len(kept.get(b["area_id"], [])) < 1]
        if not missing:
            break
        raw = json.loads(llm.complete(IDEA_INSTRUCTIONS, "Areas as json: " + json.dumps({"team": plan["team"], "areas": missing}), json_output=True))
        k, d = check_ideas(raw, plan, allowed)
        for a, xs in k.items():
            kept.setdefault(a, []).extend(xs[:IDEAS_PER_AREA])
        dropped += d
    lookup = {e["id"]: e["source"] for v in evidence.values() for e in v}
    used = {x for xs in kept.values() for i in xs for x in i["citations"]}
    return {"areas": kept, "dropped": dropped, "citations": {x: lookup[x] for x in sorted(used)}}
