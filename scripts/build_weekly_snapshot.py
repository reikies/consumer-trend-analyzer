from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.repository import KeywordRepository  # noqa: E402
from src.scoring.opportunity_score import score_snapshot_df  # noqa: E402


def build_snapshot(min_weeks: int = 2) -> pd.DataFrame:
    repo = KeywordRepository(ROOT / "data" / "keyword_research.db")
    consistent = repo.get_consistent_risers(min_weeks=min_weeks)
    if consistent.empty:
        return consistent

    scored = score_snapshot_df(consistent)
    snapshot_date = date.today().isoformat()
    scored["snapshot_date"] = snapshot_date
    scored = scored[
        [
            "snapshot_date",
            "keyword",
            "weeks_seen",
            "appearances",
            "breakout_hits",
            "avg_growth",
            "intent_score",
            "opportunity_score",
            "last_seen_date",
        ]
    ]
    repo.write_weekly_snapshot(snapshot_date=snapshot_date, snapshot_df=scored)

    output_dir = ROOT / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"weekly_snapshot_{snapshot_date}.csv"
    scored.sort_values("opportunity_score", ascending=False).to_csv(output_path, index=False)
    print(f"Weekly snapshot saved: {output_path}")
    return scored


def main() -> None:
    parser = argparse.ArgumentParser(description="Build weekly consistent-riser snapshot")
    parser.add_argument("--min-weeks", type=int, default=2, help="Minimum weekly appearances to include")
    args = parser.parse_args()

    snapshot = build_snapshot(min_weeks=args.min_weeks)
    if snapshot.empty:
        print("No consistent risers yet. Run more weekly scans and ingest results.")
    else:
        print(snapshot.sort_values("opportunity_score", ascending=False).head(20).to_string(index=False))


if __name__ == "__main__":
    main()
