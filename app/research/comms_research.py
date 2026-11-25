"""The team's own communication research, for the agent (DECISIONS.md H1 row 8).

Two sources, both already used by the product:
- knowledge/evidence_cards.json: findings from peer-reviewed papers, each with its setting, limits and page.
- data/organizational/research_themes/q12_theme_mapping.json: which cards back each survey area, the evidence
  checklist and strength label, the habits to practise and the question to ask the team.

`area_research()` returns the whole research record behind one focus area, so a manager can ask why an area is
flagged, what the evidence is, how strong it is and what its limits are. `cards()` exposes the cards to the
keyword search alongside the Gallup library.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CARDS = ROOT / "knowledge" / "evidence_cards.json"
MAPPING = ROOT / "data" / "organizational" / "research_themes" / "q12_theme_mapping.json"


@lru_cache(maxsize=1)
def _load():
    cards_doc = json.loads(CARDS.read_text(encoding="utf-8"))
    mapping = json.loads(MAPPING.read_text(encoding="utf-8"))
    return cards_doc, mapping


def _usable(card: dict) -> bool:
    """Same rule as the Tool 1 rewriter (app/tool1/cards.py): cards approved as is, or approved after edits."""
    return (card.get("review") or {}).get("decision", "Approve") in ("Approve", "Edit")


def _citation(card: dict, names: dict) -> str:
    return f"{names.get(card['source'], card['source'])}, {card['locator']}"


@lru_cache(maxsize=1)
def cards() -> list[dict]:
    """Approved evidence cards as search passages (decision Approve or Edit, as in Tool 1)."""
    doc, mapping = _load()
    names = doc["sources"]
    areas_of = {}
    for q, a in mapping["areas"].items():
        for cid in a["card_ids"]:
            areas_of.setdefault(cid, []).append(a.get("plain_label") or q)
    out = []
    for c in doc["cards"]:
        if not _usable(c):
            continue
        out.append({
            "id": c["id"], "doc_id": c["id"].split("-")[0], "kind": "evidence card",
            "title": names.get(c["source"], c["source"]), "source": names.get(c["source"], c["source"]),
            "section": ", ".join(areas_of.get(c["id"], [])) or c["dimension"].split("_", 1)[-1].replace("_", " "),
            "locator": c["locator"], "url": None, "page": None, "published": None,
            "text": f"{c['finding']} Setting: {c['setting']}. Limits: {c['limits']}",
            "citation": _citation(c, names), "approved": True,
        })
    return out


# Plain names used to find an item from a manager's wording (DECISIONS.md H1 row 9). Team judgment, not Gallup's
# item wording. Q03, Q10 and Q12 are not in the team's communication rubric, so they only need a name to be found.
ALIASES = {
    "Q01": ["knowing what is expected", "expectations", "expected", "clarity", "role clarity"],
    "Q02": ["information and tools", "tools", "materials", "equipment", "resources", "information"],
    "Q03": ["doing what i do best", "do what i do best", "strengths", "using strengths"],
    "Q04": ["recognition", "praise", "recognised", "recognized"],
    "Q05": ["care", "cares about me", "caring", "someone cares", "relational support"],
    "Q06": ["encouragement to grow", "encourages my development", "development", "coaching"],
    "Q07": ["asking for and acting on input", "opinions count", "opinions", "input", "voice", "employee voice"],
    "Q08": ["purpose", "mission", "purpose alignment"],
    "Q09": ["quality work", "committed to quality", "team quality", "team norms", "coworkers committed"],
    "Q10": ["best friend at work", "best friend", "friendship", "friends at work", "team relationships", "relationships"],
    "Q11": ["talking about progress", "progress", "progress conversations"],
    "Q12": ["learn and grow", "learning", "opportunities to learn"],
}
OUTSIDE = {"Q03": "Doing what I do best", "Q10": "Close relationships at work (best friend at work)",
           "Q12": "Opportunities to learn and grow"}
RUBRIC = ROOT / "data" / "organizational" / "communication_rubric.csv"


@lru_cache(maxsize=1)
def _rubric_names() -> dict:
    import csv
    return {r["source_item"]: r["dimension_name"] for r in csv.DictReader(RUBRIC.open(encoding="utf-8-sig"))}


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()


def _match_area(name: str, mapping: dict) -> str | None:
    """Finds the Q12 item a manager means: by id, by the area's label, or by the longest matching plain name."""
    key = _norm(name)
    m = re.search(r"\bq\s?0?(\d{1,2})\b", key)
    if m and f"Q{int(m.group(1)):02d}" in ALIASES:
        return f"Q{int(m.group(1)):02d}"
    labels = {q: _norm(a.get("plain_label") or "") for q, a in mapping["areas"].items()}
    labels.update({q: _norm(n) for q, n in _rubric_names().items() if q not in labels or not labels[q]})
    for q, label in labels.items():
        if label and (key == label or label in key):
            return q
    best = max(((len(al), q) for q, als in ALIASES.items() for al in als if re.search(rf"\b{re.escape(al)}\b", key)), default=None)
    return best[1] if best else None


def area_research(area: str) -> dict:
    """What the team's research says about one survey item, in one of three cases:
    a focus-area candidate (Stronger or Moderate evidence), a communication item whose evidence is too weak to be
    flagged, or an item outside the team's communication rubric."""
    doc, mapping = _load()
    q = _match_area(area, mapping)
    if not q:
        return {"error": f"No survey item matches {area!r}.",
                "items": {k: (a.get("plain_label") or _rubric_names().get(k, k)) for k, a in mapping["areas"].items()} | OUTSIDE}
    if q in OUTSIDE or q not in mapping["areas"]:
        return {
            "area_id": q, "area": OUTSIDE.get(q, q), "status": "outside the communication scope",
            "can_be_a_focus_area": False,
            "reason": "This survey item is not one of the nine communication dimensions in the team's Tool 2 rubric, "
                      "so Team Diagnostic does not score it as a communication area and the team has not reviewed "
                      "research for it.",
            "communication_items": {k: (a.get("plain_label") or _rubric_names().get(k, k)) for k, a in mapping["areas"].items()},
        }
    a = mapping["areas"][q]
    names = doc["sources"]
    by_id = {c["id"]: c for c in doc["cards"]}
    checks = mapping["evidence_checklist"]["checks"]
    strength = a["evidence_strength"]
    eligible = strength in mapping["eligible_strengths"]
    out = {
        "area_id": q, "area": a.get("plain_label") or _rubric_names().get(q, q),
        "status": "can be a focus area" if eligible else "communication item, evidence too weak to be a focus area",
        "evidence_strength": strength,
        "strength_meaning": mapping["evidence_strength_meaning"].get(strength),
        "can_be_a_focus_area": eligible,
        "evidence_checks": {k: {"check": checks[k], "pass": v["pass"], "why": v["why"]} for k, v in a.get("checklist", {}).items()},
        "strength_rule": mapping["evidence_checklist"]["label_rule"],
        "habits_to_practise": a.get("plain_habits", []),
        "findings": [{"id": cid, "citation": _citation(by_id[cid], names), "finding": by_id[cid]["finding"],
                      "setting": by_id[cid]["setting"], "limits": by_id[cid]["limits"]}
                     for cid in a["card_ids"] if cid in by_id and _usable(by_id[cid])],
        "provenance": "Team research corpus. Strength labels follow the team's evidence checklist (team judgment, "
                      "not a research finding).",
    }
    if not eligible:
        out["reason"] = (f"Only items rated {' or '.join(mapping['eligible_strengths'])} by the team's evidence checklist "
                         f"can become focus areas. This item is rated {strength}"
                         + (", because no research in the team's corpus is linked to it." if strength == "None" else "."))
    return out
