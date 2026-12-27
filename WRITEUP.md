# Mini Clinical Data Platform (Dumroo Hackathon, Problem 3)

Trịnh Minh Khôi (Jack) · github.com/Jack101005/Mini-Clinical-Data-Platform-Hackathon

## Result

**66 patients**, unchanged by date shifting and matching a separate plain Python check.

## Design

Python, pandas, DuckDB. One command: `python -m clinical run --data FOLDER`. Every removed or changed row is logged with its line and rule.

**Dates:** the calendar date as written (first 10 characters of a timestamp), no time zones: the question is day based and times add re-identification risk. Invalid, future, pre birth dates removed.

**Found in the real files:** 1,249 duplicate observations (removed); 70 stop dates before the start (cleared); 14,640 eGFR rows labelled mL/min under LOINC 33914-3, which is defined per 1.73 m² (relabelled); 40 planted rows in [iU]/L or g/dL (converted). 2,222 records dated after death, mostly death certificates, kept and flagged.

**Drugs, labs:** generic names from RxNorm text, brand packs mapped. One unit per LOINC code.

**Privacy:** keyed HMAC pseudonyms for patient and encounter IDs; names, addresses, ID numbers, coordinates and payer dropped. A scan of every output found no original identifier.

**Date shift:** one offset per patient, up to 365 days either way, on every date. Plain offsets changed the answer (an 18th birthday can cross a leap day), so offsets are redrawn until every age is unchanged.

**Query API:** whitelisted diagnosis, drug and lab criteria, parameterised SQL, counts only, under 10 refused.

## Several queries that reveal one person, and my own feature

**Differencing guard (own feature):** refuses a query whose patient set differs from an earlier answer by fewer than 10 patients, an idea from tracker attacks on statistical databases (Denning and Schlörer, around 1980). Next: per user sign in, audit log and budget, checks against unions of earlier answers, rounding or noise.

## Bad inputs (`python -m clinical bad-inputs`)

HbA1c in mg or of 55% (removed), in mmol/mol (converted); 2021-02-30, year 2199, before birth, unknown patient, blank code, duplicate (removed); single out query and differencing attack (refused); query by patient ID (rejected).

## Limits and left out

Pattern based drug names; few unit conversions; guard memory lasts one server process; state, race, ethnicity kept. Left out: web interface, full differential privacy, live RxNorm lookup, time of day.

## AI log

1. Claude (Anthropic) did most of the design, code, tests and this page.

2. Wrong: a plain random date shift changed the answer; replaced with the age preserving shift. Rejected: age as days / 365.25.

3. Wrong: rules built on generated data removed 18,618 valid real rows (death certificates, eGFR labels, HbA1c 2.3 to 2.4%). Caught in the rule counts and relaxed; answer stayed 66.

4. Wrong: brand names became fake generics; fixed with a brand map and tests.

