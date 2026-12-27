from pathlib import Path

import duckdb

from clinical import research
from clinical.config import MAX_CRITERIA, MIN_COUNT

OPS = {">", ">=", "<", "<=", "="}


class QueryError(ValueError):
    pass


def _like(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _criterion(c: dict):
    kind = c.get("type")
    allowed = {
        "diagnosis": {"type", "code", "text"},
        "drug": {"type", "name", "code"},
        "lab": {"type", "code", "op", "value"},
    }
    if kind not in allowed:
        raise QueryError("type must be diagnosis, drug or lab")
    extra = set(c) - allowed[kind]
    if extra:
        raise QueryError(f"Unknown fields for {kind}: {', '.join(sorted(extra))}")
    if kind == "diagnosis":
        if c.get("code"):
            return "SELECT patient_id FROM conditions WHERE code = ?", [str(c["code"])]
        if c.get("text"):
            return "SELECT patient_id FROM conditions WHERE description ILIKE ? ESCAPE '\\'", [_like(str(c["text"]))]
        raise QueryError("diagnosis needs code or text")
    if kind == "drug":
        if c.get("name"):
            return ("SELECT patient_id FROM medications WHERE list_contains(string_split(generic, ' / '), ?)",
                    [str(c["name"]).strip().lower()])
        if c.get("code"):
            return "SELECT patient_id FROM medications WHERE code = ?", [str(c["code"])]
        raise QueryError("drug needs name or code")
    op = c.get("op", ">")
    if op not in OPS:
        raise QueryError(f"op must be one of {', '.join(sorted(OPS))}")
    if not c.get("code") or c.get("value") is None:
        raise QueryError("lab needs code and value")
    try:
        value = float(c["value"])
    except (TypeError, ValueError) as e:
        raise QueryError("lab value must be a number") from e
    return f"SELECT patient_id FROM observations WHERE code = ? AND value_num {op} ?", [str(c["code"]), value]


class QueryEngine:
    def __init__(self, db_path, min_count: int = MIN_COUNT, guard: bool = True):
        if not Path(db_path).exists():
            raise QueryError(f"Store not found: {db_path}. Run the pipeline first.")
        self.con = duckdb.connect(str(db_path), read_only=True)
        self.min_count = min_count
        self.guard = guard
        self.history: list[frozenset] = []

    def _decide(self, ids: set) -> dict:
        n = len(ids)
        if n < self.min_count:
            return {"refused": True, "reason": f"Result is below the minimum of {self.min_count} patients"}
        if self.guard:
            for previous in self.history:
                gap = len(ids ^ previous)
                if 0 < gap < self.min_count:
                    return {
                        "refused": True,
                        "reason": "Result differs from an earlier answer by fewer than "
                                  f"{self.min_count} patients, which could reveal individuals",
                    }
        self.history.append(frozenset(ids))
        return {"refused": False, "count": n}

    def count(self, criteria: list) -> dict:
        if not isinstance(criteria, list) or not criteria:
            raise QueryError("Give at least one criterion")
        if len(criteria) > MAX_CRITERIA:
            raise QueryError(f"At most {MAX_CRITERIA} criteria")
        parts = [_criterion(c if isinstance(c, dict) else {}) for c in criteria]
        sql = " INTERSECT ".join(p[0] for p in parts)
        params = [v for p in parts for v in p[1]]
        ids = {r[0] for r in self.con.execute(sql, params).fetchall()}
        return self._decide(ids)

    def research(self) -> dict:
        result = self._decide(research.cohort(self.con))
        result["question"] = research.QUESTION
        return result

    def quality(self) -> list:
        rows = self.con.execute("SELECT rule, table_name, action, rows, description FROM rules ORDER BY rule").fetchall()
        return [dict(zip(["rule", "table", "action", "rows", "description"], r)) for r in rows]
