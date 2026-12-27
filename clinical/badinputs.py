import shutil
import uuid
from pathlib import Path

import pandas as pd

from clinical import pipeline, sample
from clinical.config import DIABETES_CODE, HBA1C_CODE
from clinical.query import QueryEngine, QueryError


def _read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def _subset(data_dir: Path, dest: Path, n: int):
    dest.mkdir(parents=True)
    patients = _read(data_dir / "patients.csv").head(n)
    patients.to_csv(dest / "patients.csv", index=False)
    ids = set(patients["Id"])
    for name in ["conditions", "medications", "observations"]:
        df = _read(data_dir / f"{name}.csv")
        df[df["PATIENT"].isin(ids)].to_csv(dest / f"{name}.csv", index=False)


def _template(df: pd.DataFrame, **kw) -> dict:
    row = {c: "" for c in df.columns}
    row.update(kw)
    return row


def inject(src: Path) -> list:
    t = {n: _read(src / f"{n}.csv") for n in ["patients", "conditions", "medications", "observations"]}
    person = t["patients"].iloc[0]
    pid, birth = person["Id"], person["BIRTHDATE"][:10]
    a1c = {"CODE": HBA1C_CODE, "DESCRIPTION": "Hemoglobin A1c/Hemoglobin.total in Blood", "TYPE": "numeric"}
    cases = [
        ("observations", "HbA1c reported in mg, a unit that cannot be converted",
         _template(t["observations"], DATE="2020-05-01T10:00:00Z", PATIENT=pid, VALUE="7.0", UNITS="mg", **a1c)),
        ("observations", "HbA1c reported in mmol/mol (53 mmol/mol is about 7.0%)",
         _template(t["observations"], DATE="2020-06-01T10:00:00Z", PATIENT=pid, VALUE="53", UNITS="mmol/mol", **a1c)),
        ("observations", "HbA1c of 55%, impossible for a living person",
         _template(t["observations"], DATE="2020-07-01T10:00:00Z", PATIENT=pid, VALUE="55", UNITS="%", **a1c)),
        ("conditions", "Impossible calendar date 2021-02-30",
         _template(t["conditions"], START="2021-02-30", PATIENT=pid, CODE=DIABETES_CODE, DESCRIPTION="Diabetes")),
        ("medications", "Start date in the future (2199-01-01)",
         _template(t["medications"], START="2199-01-01T08:00:00Z", PATIENT=pid, CODE="861007",
                   DESCRIPTION="Metformin hydrochloride 500 MG Oral Tablet")),
        ("conditions", "Diagnosis dated one year before the patient was born",
         _template(t["conditions"], START=f"{int(birth[:4]) - 1}{birth[4:]}", PATIENT=pid, CODE=DIABETES_CODE,
                   DESCRIPTION="Diabetes")),
        ("observations", "Lab result for a patient who does not exist",
         _template(t["observations"], DATE="2020-05-01T10:00:00Z", PATIENT=str(uuid.uuid4()), VALUE="8.1", UNITS="%", **a1c)),
        ("conditions", "Diagnosis with a blank code",
         _template(t["conditions"], START="2019-01-01", PATIENT=pid, CODE="", DESCRIPTION="Diabetes")),
        ("conditions", "Exact copy of an existing row", t["conditions"].iloc[0].to_dict()),
    ]
    found = []
    for table, label, row in cases:
        t[table] = pd.concat([t[table], pd.DataFrame([row])], ignore_index=True)
        found.append((table, label, len(t[table]) + 1))
    for name, df in t.items():
        df.to_csv(src / f"{name}.csv", index=False)
    return found


def _numeric_code(engine: QueryEngine) -> str:
    return engine.con.execute(
        "SELECT code FROM observations WHERE value_num IS NOT NULL GROUP BY code "
        "ORDER BY COUNT(DISTINCT patient_id) DESC LIMIT 1").fetchone()[0]


def query_attacks(engine: QueryEngine) -> list:
    out = []
    code = _numeric_code(engine)
    top = engine.con.execute("SELECT MAX(value_num) FROM observations WHERE code = ?", [code]).fetchone()[0]
    single = [{"type": "lab", "code": code, "op": ">=", "value": top}]
    out.append(("Query built to single out the patient with the highest value", single, engine.count(single)))
    base = [{"type": "diagnosis", "code": DIABETES_CODE}]
    out.append(("Allowed query: all patients with diabetes", base, engine.count(base)))
    lowest = engine.con.execute(
        "SELECT MIN(m) FROM (SELECT MAX(value_num) m FROM observations o JOIN conditions c USING (patient_id) "
        "WHERE o.code = ? AND c.code = ? GROUP BY patient_id)", [code, DIABETES_CODE]).fetchone()[0]
    narrow = base + [{"type": "lab", "code": code, "op": ">", "value": lowest}]
    out.append(("Differencing attack: same query minus a handful of patients", narrow, engine.count(narrow)))
    try:
        engine.count([{"type": "patient", "id": "anything"}])
        out.append(("Query by patient ID", None, {"refused": False}))
    except QueryError as e:
        out.append(("Query by patient ID", None, {"refused": True, "reason": str(e)}))
    return out


def run_demo(data_dir=None, work="out/bad_inputs", patients: int = 300, quiet: bool = False) -> dict:
    work = Path(work)
    shutil.rmtree(work, ignore_errors=True)
    src = work / "input"
    if data_dir:
        _subset(Path(data_dir), src, patients)
    else:
        sample.generate(src, n_patients=patients, seed=11)
    cases = inject(src)
    pipeline.run(src, work / "out", work / "secret.key", quiet=True)
    rejects = pd.read_csv(work / "out" / "rejects.csv", dtype=str)
    results = []
    for table, label, row in cases:
        hit = rejects[(rejects["table_name"] == table) & (rejects["source_row"] == str(row))]
        outcome = "; ".join(f"{r.rule} {r.action}" for r in hit.itertuples()) or "accepted"
        results.append({"input": label, "file": table, "row": row, "outcome": outcome})
    engine = QueryEngine(work / "out" / "clinical.duckdb")
    attacks = [{"query": label, "result": r.get("reason") or f"count = {r['count']}"} for label, _, r in query_attacks(engine)]
    if not quiet:
        print("Bad rows added to the files:")
        for r in results:
            print(f"  {r['file']} row {r['row']}: {r['input']}\n    -> {r['outcome']}")
        print("\nQueries that try to reveal individuals:")
        for a in attacks:
            print(f"  {a['query']}\n    -> {a['result']}")
    return {"rows": results, "queries": attacks}
