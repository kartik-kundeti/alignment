"""Checks for the research library and its search tool (DECISIONS.md H1)."""
import json

from app.research.search import LIBRARY, cite, search


def _library():
    return json.loads(LIBRARY.read_text(encoding="utf-8"))


def test_every_passage_is_traceable():
    for p in _library():
        assert p["id"] and p["title"] and p["source"] == "Gallup, Inc."
        assert p.get("page") or p.get("url"), p["id"]          # a page for PDFs, a URL for web articles
        assert p["reviewer"] and p["review"]


def test_dropped_passages_are_never_returned():
    dropped = {p["id"] for p in _library() if not p["approved"]}
    assert dropped, "the review should have dropped at least the known sales passages"
    for q in ["State of the Global Workplace report contents", "partner with Gallup solutions", "Research Associate at Gallup"]:
        assert not dropped & {r["id"] for r in search(q, 20)}


def test_search_finds_the_right_document():
    cases = {
        "team conversation about survey results action plan": {"W17", "G03", "G04"},
        "employees do not know what is expected of them": {"W13", "G01"},
        "what does GrandMean mean": {"G02"},
        "my opinions seem to count employee voice": {"W15"},
    }
    for q, docs in cases.items():
        top = {r["id"].split("-")[0] for r in search(q, 3)}
        assert top & docs, (q, top)


def test_search_is_repeatable_and_cited():
    a, b = search("recognition", 5), search("recognition", 5)
    assert [r["id"] for r in a] == [r["id"] for r in b]
    assert all(r["citation"] for r in a)
    assert cite({"title": "X", "page": 2}) == "Gallup, X, p. 2"


def test_no_match_returns_nothing():
    assert search("zzqx blorf", 5) == []


def test_evidence_cards_are_searchable_and_area_research_is_complete():
    from app.research.comms_research import area_research, cards
    ids = {c["id"] for c in cards()}
    assert ids and all(c["citation"] and "Limits:" in c["text"] for c in cards())
    hits = search("supervisor positive feedback performance praise", 10)
    assert {h["id"] for h in hits} & ids              # peer-reviewed cards come back alongside Gallup passages
    rec = area_research("Recognition for good work")
    assert rec["area_id"] == "Q04" and rec["evidence_strength"] == "Moderate"
    assert rec["findings"] and all(f["limits"] and f["citation"] for f in rec["findings"])
    assert set(rec["evidence_checks"]) == {"A", "B", "C", "D"}
    assert area_research("Q04")["area_id"] == "Q04"
    assert "error" in area_research("Underwater basket weaving")


def test_every_q12_item_gets_a_reason():
    from app.research.comms_research import area_research
    expect = {
        "best friend at work": ("Q10", "outside the communication scope"),
        "learn and grow": ("Q12", "outside the communication scope"),
        "doing what I do best": ("Q03", "outside the communication scope"),
        "team quality": ("Q09", "communication item, evidence too weak to be a focus area"),
        "someone cares about me": ("Q05", "communication item, evidence too weak to be a focus area"),
        "purpose": ("Q08", "communication item, evidence too weak to be a focus area"),
        "recognition": ("Q04", "can be a focus area"),
        "opinions count": ("Q07", "can be a focus area"),
    }
    for words, (q, status) in expect.items():
        r = area_research(words)
        assert (r["area_id"], r["status"]) == (q, status), words
        assert r["can_be_a_focus_area"] == (status == "can be a focus area")
        if status != "can be a focus area":
            assert r["reason"]
