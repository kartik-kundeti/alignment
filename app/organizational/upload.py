"""Survey CSV upload for Team Diagnostic (DECISIONS.md H1 row 12).

The file has one row per survey response: department, team_id, then Q01 to Q12 scored 1 to 5 (blanks allowed).
It is checked, turned into the same team, department and company results as the simulated data, and held in
server memory only. Answers are kept per team for the resampling test but carry no respondent id, and any extra
column (such as a name or email) is ignored and never stored. Groups under 4 respondents are hidden as usual.
"""
from __future__ import annotations

import csv
import io
import re
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field

from app.organizational.themes import MINIMUM, _means, company_means, load_areas, rank_team

ITEMS = [f"Q{i:02d}" for i in range(1, 13)]
REQUIRED = ["department", "team_id"]
MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20000
MAX_TEAMS = 500
KEEP = 10            # uploaded data sets kept in memory at once
TTL = 6 * 3600       # seconds an upload stays available

TEMPLATE = ("department,team_id," + ",".join(ITEMS) + "\n"
            "Operations,Dispatch,4,3,4,5,4,3,4,4,5,4,3,4\n"
            "Operations,Dispatch,5,4,,4,4,4,3,5,4,5,4,4\n"
            "Sales,Enterprise,4,4,5,4,5,4,4,4,4,3,4,5\n")


class UploadError(ValueError):
    """A problem with the file, written so the person who uploaded it can fix it."""


@dataclass
class Dataset:
    id: str
    name: str
    areas: dict
    teams: dict
    depts: dict
    dept_of: dict
    rows: int
    warnings: list[str] = field(default_factory=list)
    created: float = field(default_factory=time.time)


_STORE: "OrderedDict[str, Dataset]" = OrderedDict()


def _clean(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip())


def parse(content: bytes) -> tuple[dict[str, list[dict[str, int]]], dict[str, str], int, list[str]]:
    """Checks the file and returns answers per team, team -> department, row count and warnings."""
    if len(content) > MAX_BYTES:
        raise UploadError("The file is larger than 5 MB.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = content.decode("cp1252")
        except UnicodeDecodeError as e:
            raise UploadError("The file is not readable text. Save it as CSV (comma separated) and try again.") from e
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise UploadError("The file is empty.")
    cols = {c.strip(): c for c in reader.fieldnames if c}
    lower = {c.lower(): c for c in cols}
    missing = [c for c in REQUIRED if c not in lower]
    if missing:
        raise UploadError(f"Missing column(s): {', '.join(missing)}. Download the template to see the layout.")
    items = [q for q in ITEMS if q in cols or q.lower() in lower]
    if not items:
        raise UploadError("No survey item columns found. Name them Q01 to Q12.")
    warnings = []
    ignored = [c for c in cols if c.lower() not in REQUIRED and c.upper() not in ITEMS]
    if ignored:
        warnings.append(f"Ignored and not stored: {', '.join(sorted(ignored)[:8])}" + (" and more" if len(ignored) > 8 else "") + ".")
    areas = load_areas()
    absent = [areas[q].plain_label for q in areas if q not in items]
    if absent:
        warnings.append(f"No column for: {', '.join(absent)}. These areas cannot be scored.")

    people: dict[str, list[dict[str, int]]] = {}
    dept_of: dict[str, str] = {}
    errors, n = [], 0
    for line, row in enumerate(reader, start=2):
        n += 1
        if n > MAX_ROWS:
            raise UploadError(f"More than {MAX_ROWS:,} rows. Split the file or upload team-level samples.")
        get = lambda c: (row.get(cols.get(c) or cols.get(lower.get(c.lower(), ""), "")) or "").strip()
        team, dept = _clean(get("team_id")), _clean(get("department"))
        if not team or not dept:
            errors.append(f"row {line}: department or team_id is blank")
            continue
        if dept_of.setdefault(team, dept) != dept:
            errors.append(f"row {line}: team {team!r} is listed under both {dept_of[team]!r} and {dept!r}")
            continue
        answers = {}
        for q in items:
            v = get(q)
            if v == "":
                continue
            if not re.fullmatch(r"[1-5](\.0)?", v):
                errors.append(f"row {line}: {q} is {v!r}; scores must be whole numbers from 1 to 5")
                break
            answers[q] = int(float(v))
        else:
            if answers:
                people.setdefault(team, []).append(answers)
        if len(errors) >= 10:
            break
    if errors:
        raise UploadError("Please fix these rows and upload again: " + "; ".join(errors[:10]) + (" (first 10 shown)" if len(errors) >= 10 else "") + ".")
    if not people:
        raise UploadError("No rows with scores were found.")
    if len(people) > MAX_TEAMS:
        raise UploadError(f"More than {MAX_TEAMS} teams.")
    small = sorted(t for t, rows in people.items() if len(rows) < MINIMUM)
    if small:
        warnings.append(f"{len(small)} team(s) have fewer than {MINIMUM} responses and are hidden: {', '.join(small[:6])}"
                        + (" and more" if len(small) > 6 else "") + ".")
    return people, dept_of, n, warnings


def build(content: bytes, filename: str) -> Dataset:
    """Same rules as the simulated data: team and department results compared with the company average."""
    people, dept_of, rows, warnings = parse(content)
    areas = load_areas()
    item_list = list(areas)
    means = {t: _means(p, item_list) for t, p in people.items()}
    means = {t: {q: m for q, m in ms.items() if m is not None} for t, ms in means.items()}
    counts = {t: {q: sum(1 for r in p if q in r) for q in item_list} for t, p in people.items()}
    company = company_means(means, counts)
    teams = {t: rank_team(t, means[t], areas, company, people[t], MINIMUM, counts[t]) for t in people}
    pooled: dict[str, list[dict[str, int]]] = {}
    for t, p in people.items():
        pooled.setdefault(dept_of[t], []).extend(p)
    depts = {}
    for d, p in pooled.items():
        dm = {q: m for q, m in _means(p, item_list).items() if m is not None}
        dc = {q: sum(1 for r in p if q in r) for q in item_list}
        depts[d] = rank_team(d, dm, areas, company, p, MINIMUM, dc)
    if all(r.suppressed for r in teams.values()):
        raise UploadError(f"Every team has fewer than {MINIMUM} responses, so no results can be shown.")
    ds = Dataset(uuid.uuid4().hex[:12], _clean(filename or "Uploaded survey")[:80], areas, teams, depts, dept_of, rows, warnings)
    _expire()
    _STORE[ds.id] = ds
    while len(_STORE) > KEEP:
        _STORE.popitem(last=False)
    return ds


def _expire():
    now = time.time()
    for k in [k for k, d in _STORE.items() if now - d.created > TTL]:
        del _STORE[k]


def get(dataset_id: str) -> Dataset | None:
    _expire()
    return _STORE.get(dataset_id)
