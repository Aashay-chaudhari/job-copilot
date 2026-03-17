from __future__ import annotations

import argparse
from dataclasses import asdict
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from job_copilot.env import load_dotenv
from job_copilot.services.prep import generate_prep
from job_copilot.services.profile import load_profile
from job_copilot.services.scoring import compute_fit_score
from job_copilot.services.web_jobs import discover_and_parse_jobs
from job_copilot.storage import get_connection, init_db, update_job_analysis, upsert_job, upsert_prep_artifacts


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one Google discovery query into the local SQLite database.")
    parser.add_argument("--query", required=True, help="Google CSE query to run")
    parser.add_argument("--max-results", type=int, default=10, help="Maximum discovery results to request")
    return parser.parse_args()


def count_by_source(platform: str) -> int:
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) FROM jobs WHERE source_platform = ?", (platform,)).fetchone()
        return int(row[0])


def main() -> int:
    args = parse_args()
    load_dotenv()
    init_db()
    before_count = count_by_source("google_discovery")
    print(f"[discovery] query={args.query} before_count={before_count}")
    jobs = discover_and_parse_jobs(args.query, max_results=args.max_results)
    profile = load_profile()
    for job in jobs:
        job_id = upsert_job(job)
        job_data = asdict(job)
        score, fit_summary, risks_summary = compute_fit_score(job_data, profile)
        update_job_analysis(job_id, score, fit_summary, risks_summary)
        upsert_prep_artifacts(generate_prep(job_id, job_data, profile))
    after_count = count_by_source("google_discovery")
    print(f"[discovery] completed parsed={len(jobs)} before_count={before_count} after_count={after_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
