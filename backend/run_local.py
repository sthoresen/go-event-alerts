#!/usr/bin/env python3
"""Run the event pipeline on your machine.

Safe by default: reads from DynamoDB but never writes, and only processes a
few articles per source to keep OpenAI costs small. Output goes to scratch/.

    python run_local.py                      # 3 articles per source, no DB writes
    python run_local.py --limit 0            # all articles, still no DB writes
    python run_local.py --ignore-processed   # re-run articles already marked as processed
    python run_local.py --write              # REALLY write to DynamoDB (asks to confirm)

Needs backend/.env with OPENAI_API_KEY=... (git-ignored), and AWS credentials in ~/.aws.
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
PIPELINE = BACKEND / "functions" / "pipeline"


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, val = line.split("=", 1)
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=3, help="max articles per source (0 = all)")
    ap.add_argument("--ignore-processed", action="store_true", help="don't skip already-processed articles")
    ap.add_argument("--write", action="store_true", help="write results to the real DynamoDB tables")
    args = ap.parse_args()

    load_env(BACKEND / ".env")
    os.environ.setdefault("EVENTS_TABLE_NAME", "PokemonGoEvents")
    os.environ.setdefault("HASHES_TABLE_NAME", "ProcessedContentHashes")
    sys.path.insert(0, str(PIPELINE))
    import main as pipeline  # noqa: E402  (the Lambda's main.py)

    if args.limit:
        for fn_name in ("scrape_pokemon_go_news", "scrape_leek_duck"):
            original = getattr(pipeline, fn_name)
            setattr(pipeline, fn_name, lambda original=original: original()[: args.limit])

    if args.ignore_processed:
        pipeline.has_hash_been_processed = lambda _h: False

    if args.write:
        if input("This writes to the PRODUCTION DynamoDB tables. Continue? [y/N] ").strip().lower() != "y":
            return
    else:
        pipeline.write_final_events_to_db = lambda evs: print(f"[dry-run] would write {len(evs)} events")
        pipeline.delete_events_from_db = lambda ids: print(f"[dry-run] would delete {len(ids)} events")
        pipeline.record_processed_hash = lambda _h: None

    result = pipeline.run_event_pipeline()

    out_dir = BACKEND / "scratch"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"pipeline-{datetime.now():%Y%m%d-%H%M%S}.json"
    out.write_text(json.dumps(result, indent=2, default=str))
    print(f"\nResult saved to {out.relative_to(BACKEND)}")


if __name__ == "__main__":
    main()
