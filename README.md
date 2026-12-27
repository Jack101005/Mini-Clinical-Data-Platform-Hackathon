# Mini Clinical Data Platform

Turns the four raw Synthea CSV files into one clean, de-identified DuckDB store that researchers can query by count only.

## Setup

Needs Python 3.11 or newer.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run the pipeline (one command)

```
python -m clinical run --data path/to/coherent-clinical-data-csv
```

Works on any folder with the same four files and columns. Nothing about the patients is written into the code.

Outputs in `out/`:

| File | What it holds |
| --- | --- |
| `clinical.duckdb` | Clean tables: `patients`, `conditions`, `medications`, `observations`, plus `rejects`, `rules`, `meta` |
| `rejects.csv` | Every removed or changed row: file, source line number, rule, action, pseudonymous patient ID |
| `quality_report.md` | Rows per table, rows affected by each rule, research answer, date shift check |

The pseudonym key is created once in `.secret/clinical.key` (or taken from the `CLINICAL_SECRET` environment variable). Keep it private. The same key gives the same made-up IDs on every run.

## Answer the research question

```
python -m clinical research
```

## Count queries

```
python -m clinical count --diagnosis 44054006 --drug metformin
python -m clinical count --drug metformin --lab "4548-4>5.7"
python -m clinical count --diagnosis-text hypertension
```

Criteria are combined with AND. Counts under 10 are refused.

## Query API

```
python -m clinical serve
```

Open http://127.0.0.1:8000/docs

| Endpoint | Purpose |
| --- | --- |
| `POST /count` | Body: `{"criteria": [{"type": "diagnosis", "code": "44054006"}, {"type": "drug", "name": "metformin"}, {"type": "lab", "code": "4548-4", "op": ">", "value": 5.7}]}` |
| `GET /research` | The research question |
| `GET /quality` | Rule counts |
| `GET /health` | Health check |

The server remembers the answers it gave and refuses a new query whose patient set differs from an earlier one by fewer than 10 patients.

## Bad input tests

```
python -m clinical bad-inputs --data path/to/coherent-clinical-data-csv
```

Takes 300 real patients into a scratch folder, adds nine bad rows, runs the pipeline, and shows what happened to each row. Then it runs queries that try to single out a person. Without `--data` it uses generated test data.

## Tests

```
python -m pytest -q
```

The tests use generated Synthea style data and check the research answer against a separate plain Python implementation.

## Data

Coherent Data Set, MITRE, CC BY 4.0. The data is not included in this repository.
