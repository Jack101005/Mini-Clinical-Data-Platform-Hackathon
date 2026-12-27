import datetime as dt

import pandas as pd

from clinical.config import MIN_YEAR

ISO = r"^\d{4}-\d{2}-\d{2}(?:[T ].*)?$"


def parse_calendar(values: pd.Series, today: dt.date | None = None):
    today = today or dt.date.today()
    text = values.fillna("").astype(str).str.strip()
    blank = text.eq("")
    shaped = text.str.match(ISO)
    parsed = pd.to_datetime(text.str.slice(0, 10).where(shaped), format="%Y-%m-%d", errors="coerce")
    invalid = ~blank & parsed.isna()
    in_range = parsed.dt.year.ge(MIN_YEAR) & parsed.le(pd.Timestamp(today))
    out_of_range = parsed.notna() & ~in_range
    status = pd.Series("ok", index=values.index, dtype=object)
    status[blank] = "blank"
    status[invalid] = "invalid"
    status[out_of_range] = "out_of_range"
    return parsed.where(status.eq("ok")), status
