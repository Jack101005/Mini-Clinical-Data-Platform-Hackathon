import csv
import datetime as dt
import random
import uuid
from pathlib import Path

PATIENT_COLS = ["Id", "BIRTHDATE", "DEATHDATE", "SSN", "DRIVERS", "PASSPORT", "PREFIX", "FIRST", "LAST",
                "SUFFIX", "MAIDEN", "MARITAL", "RACE", "ETHNICITY", "GENDER", "BIRTHPLACE", "ADDRESS",
                "CITY", "STATE", "COUNTY", "ZIP", "LAT", "LON", "HEALTHCARE_EXPENSES", "HEALTHCARE_COVERAGE"]
CONDITION_COLS = ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"]
MEDICATION_COLS = ["START", "STOP", "PATIENT", "PAYER", "ENCOUNTER", "CODE", "DESCRIPTION", "BASE_COST",
                   "PAYER_COVERAGE", "DISPENSES", "TOTALCOST", "REASONCODE", "REASONDESCRIPTION"]
OBSERVATION_COLS = ["DATE", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION", "VALUE", "UNITS", "TYPE"]

METFORMIN = [
    ("860975", "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet"),
    ("861007", "Metformin hydrochloride 500 MG Oral Tablet"),
    ("1243019", "sitagliptin 50 MG / Metformin hydrochloride 1000 MG Oral Tablet [Janumet]"),
]
OTHER_DRUGS = [
    ("314076", "lisinopril 10 MG Oral Tablet"),
    ("310798", "Hydrochlorothiazide 25 MG Oral Tablet"),
    ("1049221", "Acetaminophen 325 MG / Oxycodone Hydrochloride 5 MG Oral Tablet"),
    ("895994", "120 ACTUAT Fluticasone propionate 0.044 MG/ACTUAT Metered Dose Inhaler"),
]
FIRST = ["Ana", "Bao", "Chen", "Dara", "Eli", "Femi", "Gia", "Hana", "Ivan", "Jae", "Kofi", "Lan"]
LAST = ["Nguyen", "Smith", "Okafor", "Garcia", "Kim", "Silva", "Tran", "Muller", "Patel", "Ivanova"]


def _day(d: dt.date) -> str:
    return d.isoformat()


def _stamp(d: dt.date, rng: random.Random) -> str:
    return f"{d.isoformat()}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}Z"


def _between(rng, a: dt.date, b: dt.date) -> dt.date:
    return a + dt.timedelta(days=rng.randint(0, max(0, (b - a).days)))


def generate(folder, n_patients: int = 300, seed: int = 7, end: dt.date = dt.date(2022, 6, 30)):
    rng = random.Random(seed)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    patients, conditions, medications, observations = [], [], [], []
    for _ in range(n_patients):
        pid = str(uuid.UUID(int=rng.getrandbits(128)))
        birth = _between(rng, dt.date(1935, 1, 1), dt.date(2012, 12, 31))
        if rng.random() < 0.05:
            birth = dt.date(rng.choice([1960, 1972, 1984, 1996, 2000, 2004]), 2, 29)
        death = _between(rng, birth + dt.timedelta(days=3650), end) if rng.random() < 0.1 else None
        last = death or end
        patients.append({
            "Id": pid, "BIRTHDATE": _day(birth), "DEATHDATE": _day(death) if death else "",
            "SSN": f"999-{rng.randint(10, 99)}-{rng.randint(1000, 9999)}", "DRIVERS": f"S999{rng.randint(10000, 99999)}",
            "PASSPORT": f"X{rng.randint(10000000, 99999999)}X", "PREFIX": "", "FIRST": rng.choice(FIRST) + str(rng.randint(100, 999)),
            "LAST": rng.choice(LAST) + str(rng.randint(100, 999)), "SUFFIX": "", "MAIDEN": "", "MARITAL": rng.choice(["M", "S", ""]),
            "RACE": rng.choice(["white", "black", "asian", "other"]), "ETHNICITY": rng.choice(["hispanic", "nonhispanic"]),
            "GENDER": rng.choice(["M", "F"]), "BIRTHPLACE": "Springfield  Massachusetts  US",
            "ADDRESS": f"{rng.randint(1, 999)} Example Lane Unit {rng.randint(1, 99)}", "CITY": "Springfield",
            "STATE": "Massachusetts", "COUNTY": "Hampden County", "ZIP": f"01{rng.randint(100, 999)}",
            "LAT": f"{42 + rng.random():.6f}", "LON": f"{-72 - rng.random():.6f}",
            "HEALTHCARE_EXPENSES": f"{rng.uniform(1000, 900000):.2f}", "HEALTHCARE_COVERAGE": f"{rng.uniform(0, 90000):.2f}",
        })
        enc = lambda: str(uuid.UUID(int=rng.getrandbits(128)))
        start_care = birth + dt.timedelta(days=rng.randint(0, 3650))
        if start_care >= last:
            continue
        if rng.random() < 0.55:
            conditions.append({"START": _day(_between(rng, start_care, last)), "STOP": "", "PATIENT": pid,
                               "ENCOUNTER": enc(), "CODE": "44054006", "DESCRIPTION": "Diabetes"})
        if rng.random() < 0.4:
            conditions.append({"START": _day(_between(rng, start_care, last)), "STOP": "", "PATIENT": pid,
                               "ENCOUNTER": enc(), "CODE": "38341003", "DESCRIPTION": "Hypertension"})
        first_met = None
        if rng.random() < 0.55:
            if rng.random() < 0.15:
                first_met = birth.replace(year=birth.year + 18) if not (birth.month == 2 and birth.day == 29) else dt.date(birth.year + 18, 3, 1)
                first_met += dt.timedelta(days=rng.choice([-1, 0, 1]))
            else:
                first_met = _between(rng, start_care, last - dt.timedelta(days=30))
            if first_met < birth or first_met >= last:
                first_met = None
        if first_met:
            for k in range(rng.randint(1, 3)):
                d = first_met if k == 0 else _between(rng, first_met, last)
                code, desc = rng.choice(METFORMIN)
                stop = _between(rng, d, last)
                medications.append({"START": _stamp(d, rng), "STOP": _stamp(stop, rng), "PATIENT": pid, "PAYER": enc(),
                                    "ENCOUNTER": enc(), "CODE": code, "DESCRIPTION": desc, "BASE_COST": "2.5",
                                    "PAYER_COVERAGE": "0", "DISPENSES": "12", "TOTALCOST": "30", "REASONCODE": "44054006",
                                    "REASONDESCRIPTION": "Diabetes"})
        for _ in range(rng.randint(0, 3)):
            code, desc = rng.choice(OTHER_DRUGS)
            d = _between(rng, start_care, last)
            medications.append({"START": _stamp(d, rng), "STOP": "", "PATIENT": pid, "PAYER": enc(), "ENCOUNTER": enc(),
                                "CODE": code, "DESCRIPTION": desc, "BASE_COST": "1", "PAYER_COVERAGE": "0",
                                "DISPENSES": "1", "TOTALCOST": "1", "REASONCODE": "", "REASONDESCRIPTION": ""})
        for _ in range(rng.randint(0, 5)):
            if first_met and rng.random() < 0.6:
                d = first_met + dt.timedelta(days=rng.choice([-200, -1, 0, 0, 1, 30, 400]))
            else:
                d = _between(rng, start_care, last)
            if d < birth or d > last:
                continue
            value = rng.choice([5.2, 5.6, 5.7, 5.71, 5.8, 6.4, 7.1, 8.3])
            units = "%"
            if rng.random() < 0.1:
                value, units = round((value - 2.15) * 10.929, 1), "mmol/mol"
            observations.append({"DATE": _stamp(d, rng), "PATIENT": pid, "ENCOUNTER": enc(), "CODE": "4548-4",
                                 "DESCRIPTION": "Hemoglobin A1c/Hemoglobin.total in Blood", "VALUE": str(value),
                                 "UNITS": units, "TYPE": "numeric"})
        for _ in range(rng.randint(1, 4)):
            d = _between(rng, start_care, last)
            observations.append({"DATE": _stamp(d, rng), "PATIENT": pid, "ENCOUNTER": enc(), "CODE": "29463-7",
                                 "DESCRIPTION": "Body Weight", "VALUE": f"{rng.uniform(40, 120):.1f}",
                                 "UNITS": "kg", "TYPE": "numeric"})
        observations.append({"DATE": _stamp(_between(rng, start_care, last), rng), "PATIENT": pid, "ENCOUNTER": enc(),
                             "CODE": "72166-2", "DESCRIPTION": "Tobacco smoking status",
                             "VALUE": rng.choice(["Never smoked tobacco (finding)", "Former smoker (finding)"]),
                             "UNITS": "", "TYPE": "text"})
    for rows in (conditions, medications, observations):
        for r in rng.sample(rows, k=max(1, len(rows) // 40)):
            rows.append(dict(r))
        rng.shuffle(rows)
    for r in rng.sample(medications, k=max(1, len(medications) // 50)):
        r["REASONCODE"] = ""
    for r in rng.sample(conditions, k=max(1, len(conditions) // 60)):
        if r["CODE"] != "44054006":
            r["DESCRIPTION"] = ""
    for name, cols, rows in [("patients", PATIENT_COLS, patients), ("conditions", CONDITION_COLS, conditions),
                             ("medications", MEDICATION_COLS, medications), ("observations", OBSERVATION_COLS, observations)]:
        with open(folder / f"{name}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
    return folder
