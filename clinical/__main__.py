import argparse
import json
import sys
from pathlib import Path

from clinical.pipeline import PipelineError


def _lab(text: str) -> dict:
    for op in [">=", "<=", ">", "<", "="]:
        if op in text:
            code, value = text.split(op, 1)
            return {"type": "lab", "code": code.strip(), "op": op, "value": float(value)}
    raise argparse.ArgumentTypeError("Use CODE>VALUE, for example 4548-4>5.7")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m clinical")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Clean, de-identify and load a data folder")
    run.add_argument("--data", required=True)
    run.add_argument("--out", default="out")
    run.add_argument("--secret", default=".secret/clinical.key")
    research = sub.add_parser("research", help="Answer the metformin and HbA1c question")
    research.add_argument("--out", default="out")
    count = sub.add_parser("count", help="Count patients matching all criteria")
    count.add_argument("--out", default="out")
    count.add_argument("--diagnosis", action="append", default=[], help="SNOMED code")
    count.add_argument("--diagnosis-text", action="append", default=[])
    count.add_argument("--drug", action="append", default=[], help="Generic name, for example metformin")
    count.add_argument("--lab", action="append", default=[], type=_lab, help="CODE>VALUE, for example 4548-4>5.7")
    serve = sub.add_parser("serve", help="Start the query API")
    serve.add_argument("--out", default="out")
    serve.add_argument("--port", type=int, default=8000)
    bad = sub.add_parser("bad-inputs", help="Add bad rows and attack queries, then show how the pipeline reacts")
    bad.add_argument("--data", default=None, help="Real data folder to sample from. Without it, synthetic data is used")
    bad.add_argument("--work", default="out/bad_inputs")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            from clinical.pipeline import run as run_pipeline
            run_pipeline(args.data, args.out, args.secret)
        elif args.command in ("research", "count"):
            from clinical.query import QueryEngine
            engine = QueryEngine(Path(args.out) / "clinical.duckdb")
            if args.command == "research":
                print(json.dumps(engine.research(), indent=2))
            else:
                criteria = ([{"type": "diagnosis", "code": c} for c in args.diagnosis]
                            + [{"type": "diagnosis", "text": t} for t in args.diagnosis_text]
                            + [{"type": "drug", "name": d} for d in args.drug] + args.lab)
                print(json.dumps(engine.count(criteria), indent=2))
        elif args.command == "serve":
            import uvicorn
            from clinical.api import create_app
            uvicorn.run(create_app(Path(args.out) / "clinical.duckdb"), host="127.0.0.1", port=args.port)
        elif args.command == "bad-inputs":
            from clinical.badinputs import run_demo
            run_demo(args.data, args.work)
    except (PipelineError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
