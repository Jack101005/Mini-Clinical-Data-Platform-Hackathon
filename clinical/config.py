DIABETES_CODE = "44054006"
HBA1C_CODE = "4548-4"
HBA1C_UNIT = "%"
HBA1C_THRESHOLD = 5.7
HBA1C_PLAUSIBLE = (2.0, 20.0)
METFORMIN = "metformin"
ADULT_AGE = 18
MIN_COUNT = 10
MIN_YEAR = 1900
MAX_CRITERIA = 6

FILES = {
    "patients": "patients.csv",
    "conditions": "conditions.csv",
    "medications": "medications.csv",
    "observations": "observations.csv",
}

REQUIRED = {
    "patients": ["ID", "BIRTHDATE"],
    "conditions": ["START", "PATIENT", "CODE"],
    "medications": ["START", "PATIENT", "CODE"],
    "observations": ["DATE", "PATIENT", "CODE", "VALUE"],
}

EVENT_DATE = {"conditions": "START", "medications": "START", "observations": "DATE"}
EVENT_STOP = {"conditions": "STOP", "medications": "STOP", "observations": None}

RULES = {
    "P1": ("patients", "Exact duplicate patient row", "removed"),
    "P2": ("patients", "Missing patient ID", "removed"),
    "P3": ("patients", "Same patient ID with different details, first kept", "removed"),
    "P4": ("patients", "Missing, invalid or out of range birth date", "removed"),
    "P5": ("patients", "Invalid death date cleared", "fixed"),
    "P6": ("patients", "Death date before birth date cleared", "fixed"),
    "P7": ("patients", "Blank gender, race or ethnicity set to unknown", "fixed"),
    "E1": ("events", "Exact duplicate row", "removed"),
    "E2": ("events", "Patient not in patients file", "removed"),
    "E3": ("events", "Missing date", "removed"),
    "E4": ("events", "Invalid date", "removed"),
    "E5": ("events", "Date before 1900 or in the future", "removed"),
    "E6": ("events", "Date before the patient's birth", "removed"),
    "E7": ("events", "Date after the patient's death, kept because records such as death certificates are written after death", "kept"),
    "E8": ("events", "Invalid stop date cleared", "fixed"),
    "E9": ("events", "Stop date before start date cleared", "fixed"),
    "E10": ("events", "Missing code", "removed"),
    "E11": ("events", "Blank description filled from the code", "fixed"),
    "M1": ("medications", "Drug name could not be reduced to a generic name", "kept"),
    "O1": ("observations", "Missing value", "removed"),
    "O2": ("observations", "Non numeric value for a numeric test", "removed"),
    "O3": ("observations", "Unit cannot be converted to the test's standard unit", "removed"),
    "O4": ("observations", "Value or unit label converted to the test's standard unit", "fixed"),
    "O5": ("observations", "Blank unit filled with the test's only unit", "fixed"),
    "O6": ("observations", "Blank unit and the test has several units", "removed"),
    "O7": ("observations", "HbA1c outside the plausible range", "removed"),
}
