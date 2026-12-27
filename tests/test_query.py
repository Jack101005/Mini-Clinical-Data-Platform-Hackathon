import pytest
from fastapi.testclient import TestClient

from clinical.api import create_app
from clinical.badinputs import run_demo
from clinical.query import QueryEngine, QueryError


@pytest.fixture
def engine(built):
    return QueryEngine(built["out"] / "clinical.duckdb")


def test_research_matches_pipeline(engine, built):
    assert engine.research()["count"] == built["summary"]["answer_count"]


def test_small_counts_refused(engine):
    r = engine.count([{"type": "diagnosis", "text": "no such disease"}])
    assert r["refused"] and "count" not in r


def test_differencing_guard(engine):
    base = [{"type": "diagnosis", "code": "44054006"}]
    assert not engine.count(base)["refused"]
    top = engine.con.execute(
        "SELECT MIN(m) FROM (SELECT MAX(value_num) m FROM observations o JOIN conditions c USING (patient_id) "
        "WHERE o.code = '29463-7' AND c.code = '44054006' GROUP BY patient_id)").fetchone()[0]
    r = engine.count(base + [{"type": "lab", "code": "29463-7", "op": ">", "value": top}])
    assert r["refused"] and "differs" in r["reason"]


def test_hostile_text_is_safe(engine):
    r = engine.count([{"type": "diagnosis", "text": "%'; DROP TABLE patients; --"}])
    assert r["refused"]
    assert engine.con.execute("SELECT COUNT(*) FROM patients").fetchone()[0] > 0


@pytest.mark.parametrize("bad", [
    [], [{"type": "patient", "id": "x"}], [{"type": "lab", "code": "4548-4", "op": "!=", "value": 1}],
    [{"type": "diagnosis", "code": "1", "patient_id": "x"}], [{"type": "lab", "code": "4548-4", "value": "abc"}],
])
def test_bad_queries_rejected(engine, bad):
    with pytest.raises(QueryError):
        engine.count(bad)


def test_api(built):
    client = TestClient(create_app(built["out"] / "clinical.duckdb"))
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/research").json()["count"] == built["summary"]["answer_count"]
    ok = client.post("/count", json={"criteria": [{"type": "drug", "name": "metformin"}]})
    assert ok.status_code == 200 and ok.json()["count"] >= 10
    assert client.post("/count", json={"criteria": [{"type": "patient", "id": "x"}]}).status_code == 422
    assert client.post("/count", json={"criteria": [{"type": "drug", "name": "x"}], "limit": 1}).status_code == 422
    assert len(client.get("/quality").json()) > 10


def test_bad_inputs_demo(tmp_path):
    out = run_demo(None, tmp_path / "bad", patients=300, quiet=True)
    outcomes = [r["outcome"] for r in out["rows"]]
    assert outcomes == ["O3 removed", "O4 fixed", "O7 removed", "E4 removed", "E5 removed", "E6 removed",
                        "E2 removed", "E10 removed", "E1 removed"]
    results = [q["result"] for q in out["queries"]]
    assert "below the minimum" in results[0]
    assert results[1].startswith("count = ")
    assert "differs" in results[2]
    assert "type must be" in results[3]
