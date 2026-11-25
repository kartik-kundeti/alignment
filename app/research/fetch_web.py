"""Fetches the Gallup web sources for the research library (DECISIONS.md H1 row 4).

For each URL it saves the raw HTML (knowledge/gallup/web_raw/, not committed) and the readable article text with
title, publication date and URL (knowledge/gallup/web_text/<id>.json). Only text inside the page's <article> (or
<main>) element is kept, and only headings, paragraphs and list items, so menus, adverts and footers are left out.

Run:  .venv/Scripts/python -m app.research.fetch_web
"""
from __future__ import annotations

import html
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "knowledge" / "gallup" / "web_raw"
TEXT = ROOT / "knowledge" / "gallup" / "web_text"

# id, url, areas it was chosen for. Numbers in comments match the candidate list shown to the user on 2026-11-13.
SOURCES = [
    ("W01", "https://www.gallup.com/workplace/321725/gallup-q12-meta-analysis-report.aspx", "all"),            # 1
    ("W03", "https://www.gallup.com/workplace/349484/state-of-the-global-workplace.aspx", "context"),          # 3
    ("W04", "https://www.gallup.com/workplace/505370/great-manager-important-habit.aspx", "Q11 feedback"),     # 4
    ("W05", "https://www.gallup.com/workplace/651812/organizations-redefine-feedback-including-recognition.aspx", "Q04"),  # 5
    ("W06", "https://www.gallup.com/workplace/650174/employee-retention-depends-getting-recognition-right.aspx", "Q04"),   # 6
    ("W07", "https://www.gallup.com/workplace/392660/playing-favorites-employee-recognition.aspx", "Q04"),     # 7
    ("W08", "https://www.gallup.com/workplace/645299/strengths-weaknesses-blind-spots-managers.aspx", "Q11 feedback"),  # 8
    ("W09", "https://www.gallup.com/workplace/713033/managers-and-team-productivity.aspx", "context"),         # 9
    ("W10", "https://www.gallup.com/workplace/356045/q12-question-summary.aspx", "all"),                       # 10
    ("W11a", "https://q12.gallup.com/Public/en-us/Question/QUESTION_1", "Q01"),                                # 12
    ("W11b", "https://q12.gallup.com/Public/en-us/Question/QUESTION_2", "Q02"),                                # 11
    ("W11c", "https://q12.gallup.com/Public/en-us/Question/QUESTION_4", "Q04"),                                # 12
    ("W11d", "https://q12.gallup.com/Public/en-us/Question/QUESTION_6", "Q06"),                                # 12
    ("W11e", "https://q12.gallup.com/Public/en-us/Question/QUESTION_7", "Q07"),                                # 12
    ("W11f", "https://q12.gallup.com/Public/en-us/Question/QUESTION_11", "Q11"),                               # 12
    ("W13", "https://news.gallup.com/businessjournal/186164/employees-don-know-expected-work.aspx", "Q01"),    # 13
    ("W14", "https://www.gallup.com/workplace/236567/obsolete-annual-reviews-gallup-advice.aspx", "Q01 Q11"),  # 14
    ("W15", "https://www.gallup.com/cliftonstrengths/en/249647/giving-employees-voice-inviting-opinions.aspx", "Q07"),  # 15
    ("W16", "https://www.gallup.com/workplace/249290/encourage-differing-opinions-not-conformity.aspx", "Q07"),  # 16
    ("W17", "https://news.gallup.com/businessjournal/23956/what-to-do-with-employee-survey-results.aspx", "Q07 action plan"),  # 17
    ("W18", "https://www.gallup.com/workplace/713024/employee-engagement-and-productivity.aspx", "Q06"),       # 18
    ("W19", "https://news.gallup.com/businessjournal/104644/Eleventh-Element-Great-Managing.aspx", "Q11"),     # 19
    ("W20", "https://www.gallup.com/workplace/236570/employees-lot-managers.aspx", "communication"),           # 20
    ("W21", "https://www.gallup.com/workplace/716321/leadership-communication-at-work.aspx", "communication"), # 21
    ("W22", "https://www.gallup.com/workplace/215390/gallup-performance-management-ongoing-conversations.aspx", "communication"),  # 22
    ("W23", "https://www.gallup.com/workplace/231650/managers-excel-really-coaching-employees.aspx", "communication Q06"),  # 23
    ("W24", "https://www.gallup.com/workplace/272681/habits-world-best-managers.aspx", "communication"),       # 24
    ("W25", "https://www.gallup.com/cliftonstrengths/en/391964/conversations-foster-teamwork-workplace.aspx", "action plan"),  # 25
    ("W26", "https://www.gallup.com/workplace/316313/understanding-and-managing-remote-workers.aspx", "communication"),  # 26
    ("W27", "https://www.gallup.com/workplace/297497/covid-employees-need-leaders-right.aspx", "communication"),  # 27
    ("W28", "https://www.gallup.com/workplace/236033/managers-help-teams-focus-work-matters.aspx", "Q01 Q02"),  # 28
    # Action planning (DECISIONS.md H1 row 10)
    ("W29", "https://www.gallup.com/workplace/467504/administered-employee-engagement-survey.aspx", "action plan"),
    ("W30", "https://www.gallup.com/workplace/238001/employee-survey-results.aspx", "action plan"),
    ("W31", "https://news.gallup.com/businessjournal/162794/five-questions-ask-team.aspx", "action plan"),
    ("W32", "https://www.gallup.com/workplace/390809/implementing-workplace-survey-best-practices.aspx", "action plan"),
    ("W33", "https://news.gallup.com/businessjournal/150932/involving-employees-change.aspx", "action plan"),
]
# Candidate 2 (2020 meta-analysis PDF) is fetched separately only if the 11th edition page (W01) has no readable report text.

KEEP = {"p", "li", "h1", "h2", "h3", "h4", "blockquote"}
SKIP = {"script", "style", "nav", "aside", "footer", "form", "figure", "noscript", "button", "svg"}


class ArticleText(HTMLParser):
    """Collects text from headings, paragraphs and list items inside <article>, or <main> when there is no article."""

    def __init__(self, container: str):
        super().__init__(convert_charrefs=True)
        self.container, self.depth, self.skip, self.block, self.buf, self.blocks = container, 0, 0, None, [], []

    def handle_starttag(self, tag, attrs):
        if tag == self.container:
            self.depth += 1
        if self.depth and tag in SKIP:
            self.skip += 1
        if self.depth and not self.skip and tag in KEEP and self.block is None:
            self.block, self.buf = tag, []

    def handle_endtag(self, tag):
        if self.depth and tag in SKIP and self.skip:
            self.skip -= 1
        if tag == self.block:
            text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
            if text:
                self.blocks.append({"tag": tag, "text": text})
            self.block = None
        if tag == self.container and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if self.depth and not self.skip and self.block:
            self.buf.append(data)


def _meta(page: str, pattern: str) -> str | None:
    m = re.search(pattern, page, re.S)
    return html.unescape(m.group(1)).strip() if m else None


def extract(page: str) -> dict:
    container = "article" if "<article" in page else "main"
    p = ArticleText(container)
    p.feed(page)
    title = _meta(page, r'<meta property="og:title" content="([^"]+)"') or _meta(page, r"<title>(.*?)</title>")
    date = _meta(page, r'"datePublished"\s*:\s*"([^"]+)"') or _meta(page, r'<time datetime="([^"]+)"')
    return {"title": title, "published": (date or "")[:10] or None, "blocks": p.blocks}


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    TEXT.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": "Mozilla/5.0 (CommsAlign research library builder)"}, follow_redirects=True, timeout=30) as client:
        only = set(__import__("sys").argv[1:])
        for sid, url, areas in SOURCES:
            if only and sid not in only:
                continue
            try:
                r = client.get(url)
                status = r.status_code
            except httpx.HTTPError as e:
                print(f"{sid} FAILED {e}")
                continue
            (RAW / f"{sid}.html").write_text(r.text, encoding="utf-8")
            doc = extract(r.text) if status == 200 else {"title": None, "published": None, "blocks": []}
            doc.update({"id": sid, "url": str(r.url), "status": status, "areas": areas,
                        "words": sum(len(b["text"].split()) for b in doc["blocks"])})
            (TEXT / f"{sid}.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"{sid} {status} {doc['words']:>5} words  {doc['published']}  {doc['title']}")
            time.sleep(1)


if __name__ == "__main__":
    main()
