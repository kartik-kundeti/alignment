"""Keyword search over the approved research library: Gallup passages and the team's evidence cards (DECISIONS.md H1).

Uses BM25, a standard ranking formula from information retrieval: a passage scores higher when it contains the
query's words, more so for words that are rare across the library, with a correction so long passages do not win
just by being long. No model or outside service is involved, so results are repeatable.

    from app.research.search import search
    search("recognition team conversation", k=5)
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ROOT / "knowledge" / "gallup" / "passages.json"
K1, B = 1.5, 0.75

STOP = set("""a an and are as at be been but by can do does for from has have how i if in into is it its me my of on or
our so that the their them there these they this to was we were what when which who why will with you your about
more most than then also not no""".split())


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 4 and w.endswith("s") else w for w in words if w not in STOP]


@lru_cache(maxsize=1)
def _index():
    from app.research.comms_research import cards   # the team's own evidence cards (DECISIONS.md H1 row 8)
    passages = [p for p in json.loads(LIBRARY.read_text(encoding="utf-8")) if p.get("approved")] + cards()
    # The title and section are added to each passage's words so a heading match counts.
    docs = [tokens(" ".join(filter(None, [p["title"], p.get("section"), p["text"]]))) for p in passages]
    df = Counter(w for d in docs for w in set(d))
    avg = sum(len(d) for d in docs) / max(len(docs), 1)
    return passages, [Counter(d) for d in docs], [len(d) for d in docs], df, avg


def cite(p: dict) -> str:
    """Short citation shown to users, e.g. 'Gallup, State of the Team Conversation Outline, p. 2'."""
    if p.get("citation"):        # evidence cards carry their own academic citation
        return p["citation"]
    where = f"p. {p['page']}" if p.get("page") else (p.get("published") or "")
    return f"Gallup, {p['title']}" + (f", {where}" if where else "")


def search(query: str, k: int = 5) -> list[dict]:
    passages, tfs, lens, df, avg = _index()
    q = tokens(query)
    n = len(passages)
    scored = []
    for i, tf in enumerate(tfs):
        s = 0.0
        for w in q:
            if w in tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * (K1 + 1) / (tf[w] + K1 * (1 - B + B * lens[i] / avg))
        if s > 0:
            scored.append((s, i))
    scored.sort(reverse=True)
    out = []
    for s, i in scored[:k]:
        p = passages[i]
        out.append({"id": p["id"], "citation": cite(p), "title": p["title"], "page": p.get("page"),
                    "section": p.get("section"), "url": p.get("url"), "published": p.get("published"),
                    "kind": p.get("kind", "Gallup"),
                    "text": p["text"], "score": round(s, 2)})
    return out
