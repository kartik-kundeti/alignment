"""Survey CSV upload (DECISIONS.md H1 row 12)."""
import pytest
from fastapi.testclient import TestClient

from app.organizational.upload import TEMPLATE, UploadError, parse
from backend.main import ROOT, app

c = TestClient(app)
SIM = (ROOT / "data" / "organizational" / "simulation" / "respondents_q12_synthetic.csv").read_bytes()


def test_uploading_the_simulated_file_reproduces_the_dashboard():
    r = c.post("/api/tool2/upload", content=SIM, headers={"x-filename": "sim.csv"})
    assert r.status_code == 200
    ds = r.json()["id"]
    assert any("respondent_id" in w for w in r.json()["warnings"])     # extra columns are reported as ignored
    for team in ["SYNTHETIC_Operations_Dispatch", "SYNTHETIC_Sales_Inside", "SYNTHETIC_Finance_Audit"]:
        a = c.get(f"/api/tool2/team/{team}").json()
        b = c.get(f"/api/tool2/team/{team}?dataset={ds}").json()
        assert [(t["item_id"], t["mean"], t["status"]) for t in a["themes"]] == [(t["item_id"], t["mean"], t["status"]) for t in b["themes"]]
    for url in [f"/api/tool2/company?dataset={ds}", f"/api/tool2/overview?dataset={ds}",
                f"/api/plan/team/SYNTHETIC_Operations_Dispatch?dataset={ds}"]:
        assert c.get(url).status_code == 200
    pdf = c.get(f"/api/tool2/report/company?dataset={ds}")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_expired_or_unknown_upload_is_reported():
    assert c.get("/api/tool2/overview?dataset=doesnotexist").status_code == 410


@pytest.mark.parametrize("body, message", [
    (b"", "empty"),
    (b"team_id,Q01\nA,3\n", "Missing column"),
    (b"department,team_id,name\nX,A,Bob\n", "No survey item columns"),
    (b"department,team_id,Q01\nX,A,7\n", "whole numbers from 1 to 5"),
    (b"department,team_id,Q01\nX,A,3.5\n", "whole numbers from 1 to 5"),
    (b"department,team_id,Q01\nX,A,3\nY,A,4\n", "listed under both"),
    (b"department,team_id,Q01\nX,A,3\nX,A,4\nX,A,5\n", "fewer than 4"),
])
def test_bad_files_get_a_plain_message(body, message):
    r = c.post("/api/tool2/upload", content=body)
    assert r.status_code == 422 and message in r.json()["detail"]


def test_extra_columns_are_never_kept_and_small_teams_are_hidden():
    rows = ["department,team_id,Q01,Q02,Q04,Q06,Q07,Q11,email"]
    rows += [f"D,Big,{3 + i % 2},4,3,4,4,3,p{i}@x.org" for i in range(6)]
    rows += [f"D,Small,4,4,4,4,4,4,s{i}@x.org" for i in range(2)]
    people, dept_of, n, warnings = parse("\n".join(rows).encode())
    assert n == 8 and set(people) == {"Big", "Small"}
    assert all(set(a) <= {"Q01", "Q02", "Q04", "Q06", "Q07", "Q11"} for p in people.values() for a in p)
    assert any("email" in w for w in warnings) and any("Small" in w for w in warnings)
    r = c.post("/api/tool2/upload", content="\n".join(rows).encode())
    ds = r.json()["id"]
    small = c.get(f"/api/tool2/team/Small?dataset={ds}").json()
    assert small["suppressed"] and not small["areas"]


def test_template_parses():
    people, _, n, _ = parse(TEMPLATE.encode())
    assert n == 3 and people
    with pytest.raises(UploadError):
        parse(b"\xff\xfe\x00")
