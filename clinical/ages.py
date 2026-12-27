import pandas as pd


def age_years(birth: pd.Series, when: pd.Series) -> pd.Series:
    by, bm, bd = birth.dt.year, birth.dt.month, birth.dt.day
    ty, tm, td = when.dt.year, when.dt.month, when.dt.day
    leap = (ty % 4 == 0) & ((ty % 100 != 0) | (ty % 400 == 0))
    anniversary = (bm * 100 + bd).where(~((bm == 2) & (bd == 29) & ~leap), 228)
    return ty - by - ((tm * 100 + td) < anniversary).astype(int)
