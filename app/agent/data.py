"""What the Team Diagnostic agent may see: team-level and department-level results only (DECISIONS.md H1).

The survey answers of individual people are never loaded here. Groups under the minimum size are listed as hidden
with no scores, the same rule the dashboard uses. The same results feed a small in-memory SQLite database so the
agent can write its own read-only SQL (text-to-SQL).
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass

from app.organizational.themes import FLOOR, MINIMUM, TeamThemes, is_theme

SCHEMA = """Tables (one row per group and area; only groups with at least 4 respondents have scores):
  groups(kind TEXT, name TEXT, department TEXT, respondents INTEGER, hidden INTEGER)
      kind is 'team', 'department' or 'company'. hidden = 1 means under 4 respondents, so no scores are shown.
  scores(kind TEXT, name TEXT, department TEXT, area_id TEXT, area TEXT, mean REAL, company_mean REAL,
         diff REAL, flagged TEXT)
      mean is the group's average on a 1 to 5 scale. diff = mean - company_mean (negative = below the company).
      flagged is 'Clear gap', 'Possible gap' or NULL. An area is flagged when mean < 4 and below the company.
  areas(area_id TEXT, area TEXT, survey_item TEXT)"""


@dataclass
class SurveyView:
    areas: dict            # item_id -> Area
    teams: dict            # team_id -> TeamThemes
    depts: dict            # department -> TeamThemes
    dept_of: dict          # team_id -> department
    label: callable        # team_id -> display name
    source: str = "simulated"

    # ---------- lookups ----------
    def groups(self) -> list[dict]:
        out = [{"kind": "company", "name": "Whole company", "department": None,
                "respondents": sum(r.respondents for r in self.teams.values()), "hidden": False}]
        out += [{"kind": "department", "name": d, "department": d, "respondents": r.respondents, "hidden": r.suppressed}
                for d, r in sorted(self.depts.items())]
        out += [{"kind": "team", "name": self.label(t), "department": self.dept_of.get(t), "respondents": r.respondents,
                 "hidden": r.suppressed} for t, r in sorted(self.teams.items())]
        return out

    def find(self, kind: str, name: str) -> tuple[str, TeamThemes] | None:
        key = _norm(name)
        if kind == "team":
            for t, r in self.teams.items():
                if key in (_norm(t), _norm(self.label(t))):
                    return self.label(t), r
        if kind == "department":
            for d, r in self.depts.items():
                if key == _norm(d):
                    return d, r
        return None

    def company(self) -> dict:
        """Company mean per area (the respondent-weighted figure every group is compared with)."""
        for r in self.teams.values():
            if not r.suppressed:
                return {x.area.item_id: x.mean + x.gap for x in r.ranked}
        return {}

    def detail(self, name: str, r: TeamThemes) -> dict:
        if r.suppressed:
            return {"name": name, "hidden": True, "respondents": r.respondents,
                    "note": f"Fewer than {MINIMUM} respondents, so no results are shown for this group."}
        return {
            "name": name, "respondents": r.respondents, "average_all_areas": round(r.average, 2),
            "areas": [{"area_id": x.area.item_id, "area": x.area.plain_label, "mean": round(x.mean, 2),
                       "company_mean": round(x.mean + x.gap, 2), "diff": round(-x.gap, 2),
                       "flagged": x.status if is_theme(x) and x in r.top else None} for x in r.ranked],
            "focus_areas": [{"rank": i + 1, "area": x.area.plain_label, "status": x.status,
                             "habits": list(x.area.plain_habits), "question_for_team": x.area.manager_question}
                            for i, x in enumerate(r.top)],
            "rule": f"Focus areas are areas under {FLOOR:g} and below the company average, largest gap first, up to 3.",
        }

    # ---------- SQL ----------
    def database(self) -> sqlite3.Connection:
        db = sqlite3.connect(":memory:", check_same_thread=False)
        db.executescript("""CREATE TABLE groups(kind TEXT, name TEXT, department TEXT, respondents INTEGER, hidden INTEGER);
            CREATE TABLE scores(kind TEXT, name TEXT, department TEXT, area_id TEXT, area TEXT, mean REAL,
                                company_mean REAL, diff REAL, flagged TEXT);
            CREATE TABLE areas(area_id TEXT, area TEXT, survey_item TEXT);""")
        db.executemany("INSERT INTO groups VALUES (?,?,?,?,?)",
                       [(g["kind"], g["name"], g["department"], g["respondents"], int(g["hidden"])) for g in self.groups()])
        rows = []
        company = self.company()
        for kind, items in (("team", self.teams.items()), ("department", self.depts.items())):
            for gid, r in items:
                if r.suppressed:
                    continue
                name = self.label(gid) if kind == "team" else gid
                dept = self.dept_of.get(gid) if kind == "team" else gid
                for x in r.ranked:
                    flag = x.status if x in r.top else None
                    rows.append((kind, name, dept, x.area.item_id, x.area.plain_label, round(x.mean, 3),
                                 round(x.mean + x.gap, 3), round(-x.gap, 3), flag))
        rows += [("company", "Whole company", None, q, self.areas[q].plain_label, round(m, 3), round(m, 3), 0.0, None)
                 for q, m in company.items() if q in self.areas]
        db.executemany("INSERT INTO scores VALUES (?,?,?,?,?,?,?,?,?)", rows)
        db.executemany("INSERT INTO areas VALUES (?,?,?)", [(q, a.plain_label, a.name) for q, a in self.areas.items()])
        db.commit()
        return db


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower().removeprefix("synthetic_"))


ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def run_sql(db: sqlite3.Connection, query: str, limit: int = 100) -> dict:
    """Runs one read-only SELECT. Anything that would change data, attach files or run pragmas is refused by
    SQLite itself (through an authorizer), not just by checking the text."""
    q = query.strip().rstrip(";")
    if ";" in q:
        return {"error": "Only one statement is allowed."}
    if not re.match(r"(?is)^\s*(select|with)\b", q):
        return {"error": "Only SELECT queries are allowed."}
    db.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in ALLOWED else sqlite3.SQLITE_DENY)
    steps = [0]

    def guard():
        steps[0] += 1
        return 1 if steps[0] > 2000 else 0     # stops runaway queries
    db.set_progress_handler(guard, 1000)
    try:
        cur = db.execute(q)
        cols = [c[0] for c in cur.description or []]
        rows = cur.fetchmany(limit + 1)
    except sqlite3.Error as e:
        return {"error": f"SQL error: {e}"}
    finally:
        db.set_authorizer(None)
        db.set_progress_handler(None, 0)
    return {"columns": cols, "rows": [list(r) for r in rows[:limit]], "truncated": len(rows) > limit}
