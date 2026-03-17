from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from job_copilot.env import load_dotenv
from job_copilot.storage import get_connection, init_db


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Show local SQLite job counts.")
    parser.add_argument("--platform", help="Optional source_platform filter")
    parser.add_argument("--limit", type=int, default=10, help="Sample rows to print")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    load_dotenv()
    init_db()

    with get_connection() as conn:
        if args.platform:
            total = conn.execute("SELECT COUNT(*) FROM jobs WHERE source_platform = ?", (args.platform,)).fetchone()[0]
            print(f"total_jobs[{args.platform}]={total}")
            rows = conn.execute(
                """
                SELECT id, source_platform, company, title, location, application_url
                FROM jobs
                WHERE source_platform = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (args.platform, args.limit),
            ).fetchall()
        else:
            total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
            print(f"total_jobs={total}")
            for row in conn.execute(
                """
                SELECT source_platform, ingestion_method, COUNT(*) AS n
                FROM jobs
                GROUP BY 1, 2
                ORDER BY n DESC
                """
            ):
                print(f"source={row[0]} method={row[1]} count={row[2]}")
            rows = conn.execute(
                """
                SELECT id, source_platform, company, title, location, application_url
                FROM jobs
                ORDER BY id DESC
                LIMIT ?
                """,
                (args.limit,),
            ).fetchall()

        print("sample_rows:")
        for row in rows:
            print(
                f"id={row['id']} source={row['source_platform']} company={row['company']} "
                f"title={row['title']} location={row['location']} apply={row['application_url']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
