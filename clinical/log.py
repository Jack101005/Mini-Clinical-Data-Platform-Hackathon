import pandas as pd

from clinical.config import RULES


class RejectLog:
    def __init__(self):
        self.parts = []

    def add(self, table: str, frame: pd.DataFrame, rule: str, detail=""):
        if frame.empty:
            return
        part = pd.DataFrame({
            "table_name": table,
            "source_row": frame["_ROW"].astype(int).to_numpy(),
            "rule": rule,
            "action": RULES[rule][2],
            "detail": detail if isinstance(detail, str) else detail.loc[frame.index].astype(str).to_numpy(),
        })
        part["_PATIENT"] = frame["_PID"].to_numpy() if "_PID" in frame else ""
        self.parts.append(part)

    def frame(self, pseudonyms: dict) -> pd.DataFrame:
        cols = ["table_name", "source_row", "rule", "action", "detail", "patient_id"]
        if not self.parts:
            return pd.DataFrame(columns=cols)
        out = pd.concat(self.parts, ignore_index=True)
        out["patient_id"] = out.pop("_PATIENT").map(pseudonyms).fillna("unknown")
        return out[cols].sort_values(["table_name", "source_row", "rule"]).reset_index(drop=True)

    def counts(self, rejects: pd.DataFrame) -> pd.DataFrame:
        n = rejects.groupby(["rule", "table_name"]).size().rename("rows").reset_index()
        meta = pd.DataFrame(
            [(k, v[1], v[2]) for k, v in RULES.items()], columns=["rule", "description", "action"]
        )
        return meta.merge(n, on="rule", how="left").fillna({"rows": 0, "table_name": "-"}).astype({"rows": int})
