import datetime as dt
import json
from pathlib import Path

import duckdb
import pandas as pd

from clinical import research
from clinical.ages import age_years
from clinical.config import EVENT_DATE, EVENT_STOP, FILES, HBA1C_CODE, HBA1C_PLAUSIBLE, MIN_COUNT, REQUIRED
from clinical.dates import parse_calendar
from clinical.drugs import generic_name
from clinical.log import RejectLog
from clinical.privacy import Pseudonymizer, load_secret
from clinical.units import convert, normalize_unit, standard_units

DATE_COLUMNS = {
    "patients": ["birthdate", "deathdate"],
    "conditions": ["start", "stop"],
    "medications": ["start", "stop"],
    "observations": ["date"],
}


class PipelineError(Exception):
    pass


def read_table(folder: Path, name: str) -> pd.DataFrame:
    path = Path(folder) / FILES[name]
    if not path.exists():
        raise PipelineError(f"Missing file: {path}")
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df.columns = [c.strip().upper() for c in df.columns]
    missing = [c for c in REQUIRED[name] if c not in df.columns]
    if missing:
        raise PipelineError(f"{FILES[name]} is missing columns: {', '.join(missing)}")
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()
    df["_ROW"] = range(2, len(df) + 2)
    return df


def _content(df: pd.DataFrame) -> list:
    return [c for c in df.columns if not c.startswith("_")]


def _drop(df, mask, log, table, rule, detail=""):
    mask = mask.reindex(df.index, fill_value=False).astype(bool)
    log.add(table, df[mask], rule, detail)
    return df[~mask]


def clean_patients(df: pd.DataFrame, log: RejectLog, today: dt.date) -> pd.DataFrame:
    df = df.copy()
    df["_PID"] = df["ID"]
    df = _drop(df, df.duplicated(_content(df), keep="first"), log, "patients", "P1")
    df = _drop(df, df["ID"].eq(""), log, "patients", "P2")
    df = _drop(df, df.duplicated("ID", keep="first"), log, "patients", "P3")
    birth, status = parse_calendar(df["BIRTHDATE"], today)
    df = _drop(df, status.ne("ok"), log, "patients", "P4", status)
    df["_BIRTH"] = birth[df.index]
    death = pd.Series(pd.NaT, index=df.index, dtype=df["_BIRTH"].dtype)
    if "DEATHDATE" in df:
        parsed, status = parse_calendar(df["DEATHDATE"], today)
        bad = status.isin(["invalid", "out_of_range"])
        log.add("patients", df[bad], "P5", status)
        death = parsed.where(~bad)
        early = death.notna() & death.lt(df["_BIRTH"])
        log.add("patients", df[early], "P6")
        death = death.where(~early)
    df["_DEATH"] = death
    for col in ["GENDER", "RACE", "ETHNICITY", "STATE"]:
        if col not in df:
            df[col] = ""
        if col != "STATE":
            blank = df[col].eq("")
            log.add("patients", df[blank], "P7", col.lower())
            df.loc[blank, col] = "unknown"
    return df.set_index("ID", drop=False)


def clean_events(table: str, df: pd.DataFrame, patients: pd.DataFrame, log: RejectLog, today: dt.date):
    df = df.copy()
    df["_PID"] = df["PATIENT"]
    df = _drop(df, df.duplicated(_content(df), keep="first"), log, table, "E1")
    df = _drop(df, ~df["PATIENT"].isin(patients.index), log, table, "E2")
    when, status = parse_calendar(df[EVENT_DATE[table]], today)
    df = _drop(df, status.eq("blank"), log, table, "E3")
    df = _drop(df, status.eq("invalid"), log, table, "E4")
    df = _drop(df, status.eq("out_of_range"), log, table, "E5")
    df["_DATE"] = when[df.index]
    birth = df["PATIENT"].map(patients["_BIRTH"])
    death = df["PATIENT"].map(patients["_DEATH"])
    df = _drop(df, df["_DATE"].lt(birth), log, table, "E6")
    after_death = death[df.index].notna() & df["_DATE"].gt(death[df.index])
    log.add(table, df[after_death], "E7")
    stop_col = EVENT_STOP[table]
    if stop_col and stop_col in df:
        stop, status = parse_calendar(df[stop_col], today)
        bad = status.isin(["invalid", "out_of_range"])
        log.add(table, df[bad], "E8", status)
        stop = stop.where(~bad)
        early = stop.notna() & stop.lt(df["_DATE"])
        log.add(table, df[early], "E9")
        df["_STOP"] = stop.where(~early)
    elif stop_col:
        df["_STOP"] = pd.Series(pd.NaT, index=df.index, dtype=df["_DATE"].dtype)
    df = _drop(df, df["CODE"].eq(""), log, table, "E10")
    if "DESCRIPTION" not in df:
        df["DESCRIPTION"] = ""
    blank = df["DESCRIPTION"].eq("")
    if blank.any():
        known = df.loc[~blank].groupby("CODE")["DESCRIPTION"].agg(lambda s: s.value_counts().index[0])
        log.add(table, df[blank], "E11")
        df.loc[blank, "DESCRIPTION"] = df.loc[blank, "CODE"].map(known).fillna("unknown")
    if "ENCOUNTER" not in df:
        df["ENCOUNTER"] = ""
    return df


def clean_medications(df: pd.DataFrame, log: RejectLog) -> pd.DataFrame:
    names = {d: generic_name(d) for d in df["DESCRIPTION"].unique()}
    df["_GENERIC"] = df["DESCRIPTION"].map(names)
    unknown = df["_GENERIC"].eq("")
    log.add("medications", df[unknown], "M1")
    df.loc[unknown, "_GENERIC"] = "unknown"
    return df


def clean_observations(df: pd.DataFrame, log: RejectLog) -> pd.DataFrame:
    df = _drop(df, df["VALUE"].eq(""), log, "observations", "O1")
    vtype = df["TYPE"].str.lower() if "TYPE" in df else pd.Series("", index=df.index)
    number = pd.to_numeric(df["VALUE"], errors="coerce")
    bad = vtype.eq("numeric") & number.isna()
    df = _drop(df, bad, log, "observations", "O2")
    vtype, number = vtype[df.index], number[df.index]
    numeric = vtype.eq("numeric") | (vtype.eq("") & number.notna())
    units = (df["UNITS"] if "UNITS" in df else pd.Series("", index=df.index)).map(normalize_unit)
    df["_UNIT"] = units
    num = df[numeric]
    standard = standard_units(num["CODE"], num["_UNIT"])
    variety = num[num["_UNIT"].ne("")].groupby("CODE")["_UNIT"].nunique()
    blank = numeric & df["_UNIT"].eq("") & df["CODE"].isin(standard.keys())
    single = blank & df["CODE"].map(variety).eq(1)
    log.add("observations", df[single], "O5")
    df.loc[single, "_UNIT"] = df.loc[single, "CODE"].map(standard)
    df = _drop(df, blank & ~single, log, "observations", "O6")
    numeric, number = numeric[df.index], number[df.index]
    num = df[numeric]
    values, target, ok = convert(num["CODE"], num["_UNIT"], number[num.index], standard)
    detail = num["CODE"] + ": " + num["_UNIT"] + " to " + target
    log.add("observations", num[~ok], "O3", detail)
    changed = ok & num["_UNIT"].ne(target) & target.ne("")
    log.add("observations", num[changed], "O4", detail)
    df = df.drop(index=num.index[~ok])
    df["_VALUE_NUM"] = values.where(ok).reindex(df.index)
    df.loc[changed[changed].index, "_UNIT"] = target[changed]
    df["_VALUE_TEXT"] = df["VALUE"].where(df["_VALUE_NUM"].isna(), "")
    df["_TYPE"] = numeric[df.index].map({True: "numeric", False: "text"})
    low, high = HBA1C_PLAUSIBLE
    a1c = df["CODE"].eq(HBA1C_CODE) & df["_VALUE_NUM"].notna()
    implausible = a1c & ~df["_VALUE_NUM"].between(low, high)
    return _drop(df, implausible, log, "observations", "O7", df["_VALUE_NUM"].astype(str))


def build_frames(patients, events, pseud: Pseudonymizer):
    pmap = pseud.map("patient", patients["ID"])
    encounters = pd.concat([e["ENCOUNTER"] for e in events.values()]).unique()
    emap = pseud.map("encounter", encounters)
    frames = {
        "patients": pd.DataFrame({
            "patient_id": patients["ID"].map(pmap).to_numpy(),
            "birthdate": patients["_BIRTH"].to_numpy(),
            "deathdate": patients["_DEATH"].to_numpy(),
            "gender": patients["GENDER"].to_numpy(),
            "race": patients["RACE"].to_numpy(),
            "ethnicity": patients["ETHNICITY"].to_numpy(),
            "state": patients["STATE"].to_numpy(),
        })
    }
    for name, df in events.items():
        out = pd.DataFrame({
            "patient_id": df["PATIENT"].map(pmap).to_numpy(),
            "encounter_id": df["ENCOUNTER"].map(emap).to_numpy(),
        })
        if name == "observations":
            out["date"] = df["_DATE"].to_numpy()
        else:
            out["start"] = df["_DATE"].to_numpy()
            out["stop"] = df["_STOP"].to_numpy()
        out["code"] = df["CODE"].to_numpy()
        out["description"] = df["DESCRIPTION"].to_numpy()
        if name == "medications":
            out["generic"] = df["_GENERIC"].to_numpy()
        if name == "observations":
            out["value_num"] = df["_VALUE_NUM"].to_numpy()
            out["value_text"] = df["_VALUE_TEXT"].to_numpy()
            out["unit"] = df["_UNIT"].to_numpy()
            out["value_type"] = df["_TYPE"].to_numpy()
        frames[name] = out
    return frames, pmap


def shift_dates(frames: dict, offsets: dict) -> dict:
    shifted = {}
    for name, df in frames.items():
        df = df.copy()
        delta = pd.to_timedelta(df["patient_id"].map(offsets), unit="D")
        for col in DATE_COLUMNS[name]:
            df[col] = df[col] + delta
        shifted[name] = df
    return shifted


def age_preserving_offsets(frames: dict, pmap: dict, pseud: Pseudonymizer, max_attempts: int = 200) -> dict:
    original = {v: k for k, v in pmap.items()}
    births = frames["patients"].set_index("patient_id")["birthdate"]
    checks = [frames["patients"][["patient_id", "deathdate"]].rename(columns={"deathdate": "when"})]
    for name, df in frames.items():
        if name != "patients":
            for col in DATE_COLUMNS[name]:
                checks.append(df[["patient_id", col]].rename(columns={col: "when"}))
    checks = pd.concat(checks, ignore_index=True).dropna(subset=["when"]).drop_duplicates()
    checks["birth"] = checks["patient_id"].map(births)
    checks["age"] = age_years(checks["birth"], checks["when"])
    offsets = {p: pseud.shift_days(original[p]) for p in births.index}
    pending = checks
    for attempt in range(1, max_attempts + 1):
        delta = pd.to_timedelta(pending["patient_id"].map(offsets), unit="D")
        moved = age_years(pending["birth"] + delta, pending["when"] + delta)
        broken = set(pending.loc[moved.ne(pending["age"]), "patient_id"])
        if not broken:
            return offsets
        for p in broken:
            offsets[p] = pseud.shift_days(original[p], attempt)
        pending = checks[checks["patient_id"].isin(broken)]
    raise PipelineError("Could not find an age preserving date shift")


def load(con, frames: dict):
    for name, df in frames.items():
        con.register("_frame", df)
        cols = ", ".join(f"CAST({c} AS DATE) AS {c}" if c in DATE_COLUMNS[name] else c for c in df.columns)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT {cols} FROM _frame")
        con.unregister("_frame")


def answer(frames: dict) -> set:
    con = duckdb.connect()
    load(con, frames)
    result = research.cohort(con)
    con.close()
    return result


def show(count: int) -> str:
    return str(count) if count >= MIN_COUNT else f"fewer than {MIN_COUNT} (hidden)"


def write_report(path: Path, rules: pd.DataFrame, summary: dict):
    lines = [
        "# Data quality and research report",
        "",
        f"Research question: {research.QUESTION}.",
        f"Answer: {summary['answer']}",
        f"Same answer before and after date shifting: {summary['shift_check']}",
        "",
        "## Rows per table",
        "",
        "| Table | Raw rows | Clean rows |",
        "| --- | ---: | ---: |",
    ]
    for t, (raw, clean) in summary["rows"].items():
        lines.append(f"| {t} | {raw} | {clean} |")
    lines += ["", "## Rules and rows affected", "", "| Rule | Table | Action | Rows | Description |",
              "| --- | --- | --- | ---: | --- |"]
    for r in rules.itertuples():
        lines.append(f"| {r.rule} | {r.table_name} | {r.action} | {r.rows} | {r.description} |")
    path.write_text("\n".join(lines) + "\n")


def run(data_dir, out_dir="out", secret_path=".secret/clinical.key", today=None, quiet=False) -> dict:
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    if not data_dir.is_dir():
        raise PipelineError(f"Data folder not found: {data_dir}")
    today = today or dt.date.today()
    say = (lambda *a: None) if quiet else print
    log = RejectLog()
    raw = {}
    say("Reading patients")
    raw["patients"] = read_table(data_dir, "patients")
    patients = clean_patients(raw["patients"], log, today)
    events = {}
    for name in ["conditions", "medications", "observations"]:
        say(f"Reading {name}")
        raw[name] = read_table(data_dir, name)
        df = clean_events(name, raw[name], patients, log, today)
        if name == "medications":
            df = clean_medications(df, log)
        if name == "observations":
            df = clean_observations(df, log)
        events[name] = df
        raw[name] = len(raw[name])
    raw["patients"] = len(raw["patients"])
    pseud = Pseudonymizer(load_secret(secret_path))
    frames, pmap = build_frames(patients, events, pseud)
    say("Shifting dates and checking the research answer")
    offsets = age_preserving_offsets(frames, pmap, pseud)
    before = answer(frames)
    shifted = shift_dates(frames, offsets)
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = out_dir / "clinical.duckdb"
    db_path.unlink(missing_ok=True)
    rejects = log.frame(pmap)
    rules = log.counts(rejects)
    con = duckdb.connect(str(db_path))
    load(con, shifted)
    after = research.cohort(con)
    summary = {
        "answer": show(len(after)),
        "answer_count": len(after),
        "shift_check": "yes" if before == after else f"NO ({len(before)} before, {len(after)} after)",
        "rows": {t: (raw[t], len(shifted[t])) for t in FILES},
        "rejected_or_fixed": int(len(rejects)),
        "run_date": today.isoformat(),
    }
    con.register("_r", rejects)
    con.execute("CREATE TABLE rejects AS SELECT * FROM _r")
    con.register("_q", rules)
    con.execute("CREATE TABLE rules AS SELECT * FROM _q")
    stored = {k: v for k, v in summary.items() if k != "answer_count"}
    con.execute("CREATE TABLE meta AS SELECT ? AS summary", [json.dumps(stored)])
    con.close()
    rejects.to_csv(out_dir / "rejects.csv", index=False)
    write_report(out_dir / "quality_report.md", rules, summary)
    say(f"Answer: {summary['answer']}")
    say(f"Same answer after date shifting: {summary['shift_check']}")
    say(f"Rows rejected or fixed: {summary['rejected_or_fixed']} (see {out_dir / 'rejects.csv'})")
    return summary
