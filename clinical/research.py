from clinical.config import ADULT_AGE, DIABETES_CODE, HBA1C_CODE, HBA1C_THRESHOLD, METFORMIN

QUESTION = (
    "Patients aged 18+ at their first metformin start, with type 2 diabetes, "
    "who had at least one HbA1c above 5.7% on a later day than that first metformin date"
)

SQL = f"""
WITH first_metformin AS (
    SELECT patient_id, MIN(start) AS first_date
    FROM medications
    WHERE list_contains(string_split(generic, ' / '), '{METFORMIN}')
    GROUP BY patient_id
),
adults AS (
    SELECT f.patient_id, f.first_date
    FROM first_metformin f JOIN patients p USING (patient_id)
    WHERE f.first_date >= p.birthdate + INTERVAL {ADULT_AGE} YEAR
),
diabetic AS (
    SELECT DISTINCT patient_id FROM conditions WHERE code = '{DIABETES_CODE}'
),
high_a1c AS (
    SELECT DISTINCT o.patient_id
    FROM observations o JOIN adults a USING (patient_id)
    WHERE o.code = '{HBA1C_CODE}' AND o.value_num > {HBA1C_THRESHOLD} AND o.date > a.first_date
)
SELECT patient_id FROM adults
INTERSECT SELECT patient_id FROM diabetic
INTERSECT SELECT patient_id FROM high_a1c
"""


def cohort(con) -> set:
    return {r[0] for r in con.execute(SQL).fetchall()}
