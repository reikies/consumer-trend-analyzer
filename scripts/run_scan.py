from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.repository import KeywordRepository  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run scanner and ingest results into SQLite")
    parser.add_argument("--seeds", type=str, default="", help="Comma-separated seed keywords")
    parser.add_argument("--category", type=str, default="all", help="Scanner category")
    parser.add_argument("--scan-date", type=str, default="", help="Override scan date for ingestion (YYYY-MM-DD)")
    args = parser.parse_args()

    cmd = [sys.executable, "keyword_scanner.py", "--category", args.category]
    if args.seeds:
        cmd.extend(["--seeds", args.seeds])

    print(f"Running scanner: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=ROOT, check=False)
    if result.returncode != 0:
        raise SystemExit(result.returncode)

    scan_date = args.scan_date or date.today().isoformat()
    repo = KeywordRepository(ROOT / "data" / "keyword_research.db")
    repo.ingest_for_date(scan_date=scan_date, output_dir=ROOT / "output")
    print(f"Ingestion complete for scan_date={scan_date}")


if __name__ == "__main__":
    main()
