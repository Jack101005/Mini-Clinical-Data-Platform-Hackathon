import numpy as np
import pandas as pd

from clinical.config import HBA1C_CODE, HBA1C_UNIT

ALIASES = {
    "percent": "%", "pct": "%", "%": "%",
    "mmol/mol": "mmol/mol",
    "lb": "[lb_av]", "lbs": "[lb_av]", "[lb_av]": "[lb_av]",
    "in": "[in_i]", "[in_i]": "[in_i]",
    "degf": "[degF]", "[degf]": "[degF]", "°f": "[degF]",
    "degc": "Cel", "°c": "Cel", "cel": "Cel",
    "[iu]/l": "[iU]/L", "iu/l": "[iU]/L",
}
FIXED_UNIT = {HBA1C_CODE: HBA1C_UNIT}
GENERIC = {
    ("g/L", "g/dL"): lambda v: v / 10,
    ("g/dL", "g/L"): lambda v: v * 10,
    ("mg/L", "mg/dL"): lambda v: v / 10,
    ("mg/dL", "mg/L"): lambda v: v * 10,
    ("[lb_av]", "kg"): lambda v: v * 0.45359237,
    ("g", "kg"): lambda v: v / 1000,
    ("[in_i]", "cm"): lambda v: v * 2.54,
    ("m", "cm"): lambda v: v * 100,
    ("[degF]", "Cel"): lambda v: (v - 32) * 5 / 9,
    ("[iU]/L", "U/L"): lambda v: v,
    ("U/L", "[iU]/L"): lambda v: v,
}
SPECIFIC = {
    (HBA1C_CODE, "mmol/mol", "%"): lambda v: v / 10.929 + 2.15,
    (HBA1C_CODE, "1", "%"): lambda v: v * 100,
    ("33914-3", "mL/min", "mL/min/{1.73_m2}"): lambda v: v,
}


def normalize_unit(unit: str) -> str:
    u = str(unit or "").strip()
    return ALIASES.get(u.lower(), u)


def standard_units(codes: pd.Series, units: pd.Series) -> dict:
    frame = pd.DataFrame({"code": codes, "unit": units})
    frame = frame[frame["unit"].ne("")]
    counts = frame.groupby(["code", "unit"]).size().reset_index(name="n")
    counts = counts.sort_values(["code", "n", "unit"], ascending=[True, False, True])
    best = counts.drop_duplicates("code").set_index("code")["unit"].to_dict()
    best.update({c: u for c, u in FIXED_UNIT.items() if c in set(codes)})
    return best


def converter(code: str, src: str, dst: str):
    if src == dst:
        return lambda v: v
    return SPECIFIC.get((code, src, dst)) or GENERIC.get((src, dst))


def convert(codes: pd.Series, units: pd.Series, values: pd.Series, standard: dict):
    target = codes.map(standard).fillna("")
    out = pd.Series(np.nan, index=values.index, dtype=float)
    ok = pd.Series(False, index=values.index)
    keys = pd.DataFrame({"code": codes, "src": units, "dst": target})
    for (code, src, dst), idx in keys.groupby(["code", "src", "dst"]).groups.items():
        fn = converter(code, src, dst) if dst else None
        if fn is not None:
            out.loc[idx] = fn(values.loc[idx].astype(float))
            ok.loc[idx] = True
    return out.round(4), target, ok
