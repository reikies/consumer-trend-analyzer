from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.social_trend_radar import append_history, fetch_all_platforms  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch IG/TikTok/X social trends snapshot")
    parser.add_argument("--limit", type=int, default=50, help="Top N per platform")
    args = parser.parse_args()

    snapshot = fetch_all_platforms(limit_per_platform=args.limit)
    append_history(snapshot)

    if snapshot.empty:
        print("No social trend data fetched from sources.")
        return

    print("Fetched social trends snapshot:")
    print(snapshot.groupby("platform")["trend"].count().to_string())


if __name__ == "__main__":
    main()
