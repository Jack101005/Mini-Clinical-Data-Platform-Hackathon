import datetime as dt
import random

import pandas as pd
import pytest

from clinical.ages import age_years
from clinical.dates import parse_calendar
from clinical.drugs import contains_drug, generic_name
from clinical.units import convert, normalize_unit, standard_units
from tests.reference import _plus_years


@pytest.mark.parametrize("desc,expected", [
    ("24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet", "metformin"),
    ("Metformin hydrochloride 500 MG Oral Tablet", "metformin"),
    ("sitagliptin 50 MG / Metformin hydrochloride 1000 MG Oral Tablet [Janumet]", "metformin / sitagliptin"),
    ("Hydrochlorothiazide 25 MG / Lisinopril 10 MG Oral Tablet", "hydrochlorothiazide / lisinopril"),
    ("NDA020503 200 ACTUAT Albuterol 0.09 MG/ACTUAT Metered Dose Inhaler", "albuterol"),
    ("1 ML Epinephrine 1 MG/ML Auto-Injector", "epinephrine"),
    ("Acetaminophen 325 MG / Oxycodone Hydrochloride 5 MG Oral Tablet", "acetaminophen / oxycodone"),
    ("Glucophage 500 MG Oral Tablet", "metformin"),
    ("0.9 ML Sodium Chloride 9 MG/ML Injection", "sodium chloride"),
    ("{7 (Inert Ingredients 1 MG Oral Tablet) / 21 (Mestranol 0.05 MG / Norethindrone 1 MG Oral Tablet) } Pack [Norinyl]",
     "mestranol / norethindrone"),
    ("Acetaminophen/Hydrocodone", "acetaminophen / hydrocodone"),
    ("Camila 28 Day Pack", "norethindrone"),
    ("Levora 0.15/30 28 Day Pack", "ethinyl estradiol / levonorgestrel"),
    ("Norinyl 1+50 28 Day Pack", "mestranol / norethindrone"),
    ("Estrostep Fe 28 Day Pack", "ethinyl estradiol / ferrous fumarate / norethindrone"),
    ("Pulmozyme (Dornase Alfa)", "dornase alfa"),
    ("Carbamazepine[Tegretol]", "carbamazepine"),
    ("24hr nicotine transdermal patch", "nicotine"),
    ("Vitamin B 12 5 MG/ML Injectable Solution", "vitamin b12"),
    ("Abuse-Deterrent 12 HR Oxycodone Hydrochloride 15 MG Extended Release Oral Tablet", "oxycodone"),
    ("Levonorgestrel 0.00354 MG/HR Drug Implant", "levonorgestrel"),
    ("60 ACTUAT Fluticasone propionate 0.25 MG/ACTUAT / salmeterol 0.05 MG/ACTUAT Dry Powder Inhaler",
     "fluticasone / salmeterol"),
    ("NuvaRing 0.12/0.015 MG per 24HR 21 Day Vaginal Ring", "ethinyl estradiol / etonogestrel"),
    ("ferrous sulfate 325 MG Oral Tablet", "ferrous sulfate"),
    ("Mirena 52 MG Intrauterine System", "levonorgestrel"),
    ("desflurane 1000 MG/ML Inhalation Solution", "desflurane"),
    ("", ""),
])
def test_generic_name(desc, expected):
    assert generic_name(desc) == expected


def test_contains_drug():
    assert contains_drug("metformin / sitagliptin", "Metformin")
    assert not contains_drug("metformin extra", "metformin")


def test_parse_calendar():
    s = pd.Series(["2020-01-31", "2020-01-31T23:59:59Z", "2021-02-30", "", "2199-01-01", "1850-05-05", "31/01/2020"])
    parsed, status = parse_calendar(s, dt.date(2026, 12, 27))
    assert list(status) == ["ok", "ok", "invalid", "blank", "out_of_range", "out_of_range", "invalid"]
    assert parsed[1] == pd.Timestamp("2020-01-31")


def test_units():
    assert normalize_unit(" Percent ") == "%"
    codes = pd.Series(["4548-4", "4548-4", "4548-4", "X", "X", "X"])
    units = pd.Series(["%", "mmol/mol", "mg", "g/L", "g/dL", "g/dL"])
    values = pd.Series([6.0, 53.0, 7.0, 140.0, 13.5, 12.0])
    std = standard_units(codes, units)
    assert std == {"4548-4": "%", "X": "g/dL"}
    out, target, ok = convert(codes, units, values, std)
    assert list(ok) == [True, True, False, True, True, True]
    assert out[1] == pytest.approx(7.0, abs=0.01)
    assert out[3] == pytest.approx(14.0)


def test_age_matches_calendar_rule():
    rng = random.Random(3)
    births, whens = [], []
    for _ in range(4000):
        b = dt.date(1960, 1, 1) + dt.timedelta(days=rng.randint(0, 20000))
        if rng.random() < 0.2:
            b = dt.date(rng.choice([1964, 1980, 1996]), 2, 29)
        births.append(b)
        whens.append(_plus_years(b, 18) + dt.timedelta(days=rng.choice([-2, -1, 0, 1, 2, rng.randint(-900, 900)])))
    ages = age_years(pd.to_datetime(pd.Series(births)), pd.to_datetime(pd.Series(whens)))
    for b, w, a in zip(births, whens, ages):
        assert (a >= 18) == (w >= _plus_years(b, 18))
