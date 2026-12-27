import datetime as dt
import shutil

import duckdb
import pandas as pd
import pytest

from clinical import pipeline, sample
from tests.conftest import TODAY
from tests.reference import research_count


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_answer_matches_independent_reference(tmp_path, seed):
    data = sample.generate(tmp_path / "data", n_patients=400, seed=seed)
    summary = pipeline.run(data, tmp_path / "out", tmp_path / "k", today=TODAY, quiet=True)
    assert summary["answer_count"] == research_count(data)
    assert summary["shift_check"] == "yes"


def test_no_identifiers_in_any_output(built):
    raw = {n: pd.read_csv(built["data"] / f"{n}.csv", dtype=str, keep_default_na=False)
           for n in ["patients", "conditions", "medications", "observations"]}
    p = raw["patients"]
    secrets = set(p["Id"]) | set(p["SSN"]) | set(p["DRIVERS"]) | set(p["PASSPORT"]) | set(p["FIRST"]) \
        | set(p["LAST"]) | set(p["ADDRESS"]) | set(p["ZIP"]) | set(p["LAT"])
    for n in ["conditions", "medications", "observations"]:
        secrets |= set(raw[n]["ENCOUNTER"])
    secrets |= set(raw["medications"]["PAYER"])
    secrets.discard("")
    con = duckdb.connect(str(built["out"] / "clinical.duckdb"), read_only=True)
    seen = set()
    for (table,) in con.execute("SHOW TABLES").fetchall():
        df = con.execute(f"SELECT * FROM {table}").df()
        for col in df.columns:
            seen |= set(df[col].astype(str))
    for f in built["out"].iterdir():
        if f.suffix in (".csv", ".md"):
            text = f.read_text()
            assert not any(s in text for s in secrets if len(s) > 5)
    assert not (seen & secrets)


def test_every_date_shifted_by_same_amount_per_patient(built):
    raw_p = pd.read_csv(built["data"] / "patients.csv", dtype=str)
    raw_c = pd.read_csv(built["data"] / "conditions.csv", dtype=str).drop_duplicates()
    con = duckdb.connect(str(built["out"] / "clinical.duckdb"), read_only=True)
    pts = con.execute("SELECT patient_id, birthdate FROM patients").df()
    cond = con.execute("SELECT patient_id, start FROM conditions").df()
    assert len(cond) == len(raw_c)
    gap_raw = sorted((pd.to_datetime(raw_c["START"]) - pd.to_datetime(raw_c["PATIENT"].map(
        raw_p.set_index("Id")["BIRTHDATE"]))).dt.days)
    gap_new = sorted((pd.to_datetime(cond["start"]) - pd.to_datetime(cond["patient_id"].map(
        pts.set_index("patient_id")["birthdate"]))).dt.days)
    assert gap_raw == gap_new
    births_raw = sorted(pd.to_datetime(raw_p["BIRTHDATE"]))
    assert births_raw != sorted(pd.to_datetime(pts["birthdate"]))


def test_ids_are_stable_and_secret_dependent(built, tmp_path):
    first = duckdb.connect(str(built["out"] / "clinical.duckdb"), read_only=True).execute(
        "SELECT patient_id FROM patients ORDER BY 1").fetchall()
    pipeline.run(built["data"], tmp_path / "same", built["root"] / "secret.key", today=TODAY, quiet=True)
    again = duckdb.connect(str(tmp_path / "same" / "clinical.duckdb"), read_only=True).execute(
        "SELECT patient_id FROM patients ORDER BY 1").fetchall()
    pipeline.run(built["data"], tmp_path / "other", tmp_path / "other.key", today=TODAY, quiet=True)
    other = duckdb.connect(str(tmp_path / "other" / "clinical.duckdb"), read_only=True).execute(
        "SELECT patient_id FROM patients ORDER BY 1").fetchall()
    assert first == again
    assert not set(first) & set(other)


def test_every_removed_row_is_logged(built):
    s = built["summary"]
    con = duckdb.connect(str(built["out"] / "clinical.duckdb"), read_only=True)
    for table, (raw, clean) in s["rows"].items():
        removed = con.execute(
            "SELECT COUNT(DISTINCT source_row) FROM rejects WHERE table_name = ? AND action = 'removed'", [table]
        ).fetchone()[0]
        assert raw - clean == removed


def test_clear_errors(tmp_path):
    with pytest.raises(pipeline.PipelineError, match="not found"):
        pipeline.run(tmp_path / "nope", tmp_path / "o", tmp_path / "k", quiet=True)
    data = sample.generate(tmp_path / "d", n_patients=20, seed=2)
    df = pd.read_csv(data / "observations.csv", dtype=str).drop(columns=["VALUE"])
    df.to_csv(data / "observations.csv", index=False)
    with pytest.raises(pipeline.PipelineError, match="VALUE"):
        pipeline.run(data, tmp_path / "o", tmp_path / "k", quiet=True)
    shutil.rmtree(data)
