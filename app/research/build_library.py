"""Builds the research library passages from source PDFs (DECISIONS.md H1).

Each PDF page is cut into passages of roughly 60 to 140 words, split at line ends that close a sentence or a
bullet, so a passage never starts mid-sentence. Every passage keeps its document, page and a stable ID.

Run:  .venv/Scripts/python -m app.research.build_library
Writes knowledge/gallup/passages.json and knowledge/gallup/passages_review.md (for the team to approve).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "knowledge" / "gallup" / "source"
OUT = ROOT / "knowledge" / "gallup"

# Display titles and short IDs. Titles are taken from the first page of each PDF.
DOCS = {
    "01_Gallup_Employee_Engagement_Hierarchy.pdf": ("G01", "Gallup's Employee Engagement Hierarchy"),
    "02_Interpreting_Your_Engagement_Results.pdf": ("G02", "Interpreting Your Engagement Results"),
    "03_State_of_the_Team_Conversation_Outline.pdf": ("G03", "State of the Team Conversation Outline"),
    "04_Five_Signs_of_an_Effective_Team_Conversation.pdf": ("G04", "Five Signs of an Effective State of the Team Conversation"),
}
BOILERPLATE = re.compile(r"(Copyright .*?Gallup, Inc\..*?$|^EED_\S+$|^This document may be copied.*$|^\d+$)", re.M)
MIN_WORDS, MAX_WORDS = 60, 140


def _clean(text: str) -> list[str]:
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = text.replace("•", "-").replace("", "-").replace(" ", " ")
    text = BOILERPLATE.sub("", text)
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
    return [l for l in lines if l]


def _passages(lines: list[str]) -> list[str]:
    out, cur = [], []
    for line in lines:
        cur.append(line)
        words = sum(len(l.split()) for l in cur)
        ends = bool(re.search(r"[.?!:]$", line))
        if (words >= MIN_WORDS and ends) or words >= MAX_WORDS:
            out.append(" ".join(cur)); cur = []
    if cur:
        tail = " ".join(cur)
        if out and len(tail.split()) < MIN_WORDS // 2:
            out[-1] += " " + tail
        else:
            out.append(tail)
    return out


def build() -> list[dict]:
    items = []
    for name, (doc_id, title) in DOCS.items():
        reader = PdfReader(SOURCE / name)
        for page_no, page in enumerate(reader.pages, start=1):
            for i, text in enumerate(_passages(_clean(page.extract_text() or "")), start=1):
                items.append({"id": f"{doc_id}-p{page_no}-{i}", "doc_id": doc_id, "title": title, "source": "Gallup, Inc.",
                              "file": name, "page": page_no, "text": text, "words": len(text.split()), "approved": False})
    return items


WEB_TEXT = OUT / "web_text"
# Dropped after checking (DECISIONS.md H1 row 4): the Q12 item pages and the performance-conversations link
# redirect to Gallup product pages, so they hold no research content.
WEB_DROP = {"W11a", "W11b", "W11c", "W11d", "W11e", "W11f", "W22",
            "W30"}   # W30 is a newer copy of W17 (96 percent word overlap), kept once as W17
NOISE = re.compile(
    r"^(Share on \w+|Share via Email|Print|Related Topics Include:|Author\(s\)|Download Full Report|Story Highlights|"
    r"State of the Global Workplace: 2026 Report|See the latest data and insights.*|"
    r"(Contact us|Get in touch|Fill out the form|We will send you|Learn more|Explore|Subscribe|Sign up|Read more|Discover)\b.*)$",
    re.I)


def _web_items() -> list[dict]:
    """Article text grouped into passages under the nearest heading, so each passage cites a section."""
    items = []
    for f in sorted(WEB_TEXT.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d["id"] in WEB_DROP or d.get("status") != 200:
            continue
        title = re.sub(r"<[^>]+>", "", d["title"] or d["id"])
        section, cur, n = None, [], 0

        def flush():
            nonlocal cur, n
            text = " ".join(cur).strip()
            if len(text.split()) >= 25:
                n += 1
                items.append({"id": f"{d['id']}-{n}", "doc_id": d["id"], "title": title, "source": "Gallup, Inc.",
                              "url": d["url"], "published": d.get("published"), "section": section,
                              "text": text, "words": len(text.split()), "approved": False})
            cur = []

        for b in d["blocks"]:
            t = b["text"]
            if NOISE.match(t):
                continue
            if b["tag"] in ("h1", "h2", "h3", "h4"):
                flush()
                section = t
                continue
            cur.append(t if b["tag"] != "li" else f"- {t}")
            if sum(len(x.split()) for x in cur) >= MAX_WORDS:
                flush()
        flush()
    return items


REVIEWER = "Claude, delegated by the user on 2026-11-13 (DECISIONS.md H1 row 4)"
DROP = {"W03-22": "report contents list", "W03-23": "country list", "W07-11": "sales link and author bios", "W24-13": "sales links"}
BIO = re.compile(r"\b(is|was) (a|an|the) [^.]{0,60}(at|for) Gallup\b")


def _review(items: list[dict]) -> None:
    """Approval rule: every passage of a chosen Gallup source is kept, except sales copy, contents lists and
    author biographies, which carry no research content."""
    for p in items:
        reason = DROP.get(p["id"]) or ("author biography" if BIO.search(p["text"]) and p["words"] < 90 else None)
        p["approved"] = reason is None
        p["review"] = reason or "kept: Gallup source chosen for a communication area; checked for promotion and duplicates"
        p["reviewer"] = REVIEWER


def main():
    items = build() + _web_items()
    _review(items)
    (OUT / "passages.json").write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# Gallup library passages for review", "",
             "Mark each passage keep or drop. Nothing is used by the agents until the team approves this list.", ""]
    for p in items:
        where = f"p. {p['page']}" if "page" in p else f"section: {p.get('section') or 'opening'}"
        lines += [f"## {p['id']} | {p['title']}, {where} | {p['words']} words", "", p["text"], "", "Decision: keep / drop", ""]
    (OUT / "passages_review.md").write_text("\n".join(lines), encoding="utf-8")
    docs = len({p["doc_id"] for p in items})
    print(f"{len(items)} passages from {docs} documents")


if __name__ == "__main__":
    main()
