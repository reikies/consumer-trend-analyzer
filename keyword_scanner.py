"""
Niche Keyword Scanner - Week 1 Setup Script
===========================================
Scans Google Trends for breakout terms, rising queries, and trending
topics. Outputs CSVs you can review weekly to spot consistent risers.

Requirements:
    pip install pytrends pandas

Usage:
    python keyword_scanner.py

    # Or scan specific seed keywords:
    python keyword_scanner.py --seeds "standing desk,ergonomic chair,posture corrector"

    # Filter by category (see CATEGORIES dict below):
    python keyword_scanner.py --category health

Output:
    output/trending_searches_YYYY-MM-DD.csv
    output/breakout_queries_YYYY-MM-DD.csv
    output/seed_comparison_YYYY-MM-DD.csv
    output/regional_opportunities_YYYY-MM-DD.csv
    output/scan_log.json  (append-only log for tracking patterns over weeks)
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
import sys
import time
from datetime import date

import pandas as pd
from urllib3.util.retry import Retry

try:
    from pytrends.request import TrendReq
    from pytrends.exceptions import ResponseError, TooManyRequestsError
except ImportError:
    print("ERROR: pytrends not installed. Run: pip install pytrends")
    print("Note: pytrends was archived April 2025 but still installs and may work.")
    print("If it breaks, switch to trendspy (pip install trendspy) with adapter changes.")
    sys.exit(1)


OUTPUT_DIR = "output"
RATE_LIMIT_SLEEP = 2.0
RETRY_COMPAT_PATCH_APPLIED = False
PYTRENDS_RETRIES = 0
PYTRENDS_BACKOFF_FACTOR = 0.0
SCAN_RATE_LIMITED = False

CATEGORIES = {
    "all": 0,
    "business": 12,
    "health": 45,
    "beauty": 44,
    "fitness": 65,
    "food": 71,
    "finance": 7,
    "technology": 5,
    "real_estate": 29,
    "shopping": 18,
    "travel": 67,
    "pets": 66,
    "autos": 47,
    "education": 958,
    "jobs": 60,
    "home_garden": 11,
    "sports": 20,
}

os.makedirs(OUTPUT_DIR, exist_ok=True)


def _ensure_retry_compatibility() -> None:
    global RETRY_COMPAT_PATCH_APPLIED
    if RETRY_COMPAT_PATCH_APPLIED:
        return

    params = inspect.signature(Retry.__init__).parameters
    if "method_whitelist" in params:
        return

    original_init = Retry.__init__

    def patched_init(self, *args, method_whitelist=None, **kwargs):  # type: ignore[no-untyped-def]
        if method_whitelist is not None and "allowed_methods" not in kwargs:
            kwargs["allowed_methods"] = method_whitelist
        return original_init(self, *args, **kwargs)

    Retry.__init__ = patched_init  # type: ignore[assignment]
    RETRY_COMPAT_PATCH_APPLIED = True


def init_pytrends() -> TrendReq:
    _ensure_retry_compatibility()
    return TrendReq(
        hl="en-US",
        tz=360,
        timeout=(10, 25),
        retries=PYTRENDS_RETRIES,
        backoff_factor=PYTRENDS_BACKOFF_FACTOR,
    )


def get_trending_searches(pytrends: TrendReq) -> pd.DataFrame:
    print("\n[1/4] Fetching trending searches...")
    try:
        trending = pytrends.trending_searches(pn="united_states")
        trending.columns = ["keyword"]
        trending["source"] = "daily_trending"
        trending["scan_date"] = date.today().isoformat()
        print(f"  Found {len(trending)} trending searches")
        return trending
    except ResponseError as exc:
        print("  Info: Daily trending endpoint unavailable. Continuing without trending_searches.")
        return pd.DataFrame(columns=["keyword", "source", "scan_date"])
    except Exception as exc:  # noqa: BLE001
        print(f"  Warning: Trending searches failed: {exc}")
        return pd.DataFrame(columns=["keyword", "source", "scan_date"])


def _normalize_growth_value(value: object) -> int:
    if isinstance(value, str) and value.lower() == "breakout":
        return 5000
    try:
        return int(value)
    except Exception:  # noqa: BLE001
        return 0


def get_breakout_queries(pytrends: TrendReq, seed_keywords: list[str], category: int = 0) -> pd.DataFrame:
    global SCAN_RATE_LIMITED
    print(f"\n[2/4] Scanning breakout queries for {len(seed_keywords)} seeds...")
    all_rising: list[pd.DataFrame] = []
    logged_error = False

    for kw in seed_keywords:
        if SCAN_RATE_LIMITED:
            print("  Info: Rate limit active, skipping remaining breakout seeds.")
            break
        print(f"  Scanning: {kw}")
        try:
            pytrends.build_payload([kw], cat=category, timeframe="today 12-m", geo="US")
            time.sleep(RATE_LIMIT_SLEEP)

            related = pytrends.related_queries()
            if kw in related and related[kw]["rising"] is not None:
                rising_df = related[kw]["rising"].copy()
                rising_df["seed_keyword"] = kw
                rising_df["value_num"] = rising_df["value"].apply(_normalize_growth_value)
                rising_df["type"] = rising_df["value_num"].apply(lambda v: "BREAKOUT" if v >= 5000 else "rising")
                rising_df["scan_date"] = date.today().isoformat()
                all_rising.append(rising_df)

                breakout_count = len(rising_df[rising_df["type"] == "BREAKOUT"])
                rising_count = len(rising_df[rising_df["type"] == "rising"])
                print(f"    {breakout_count} breakout, {rising_count} rising queries")
            else:
                print("    No rising queries found")

            try:
                related_topics = pytrends.related_topics()
                if kw in related_topics and related_topics[kw]["rising"] is not None:
                    topics_df = related_topics[kw]["rising"].copy()
                    if "topic_title" in topics_df.columns:
                        topic_entries = []
                        for _, row in topics_df.iterrows():
                            value_num = _normalize_growth_value(row.get("value", 0))
                            topic_entries.append(
                                {
                                    "query": f"[TOPIC] {row.get('topic_title', 'unknown')}",
                                    "value": row.get("value", 0),
                                    "value_num": value_num,
                                    "seed_keyword": kw,
                                    "type": "BREAKOUT" if value_num >= 5000 else "rising_topic",
                                    "scan_date": date.today().isoformat(),
                                }
                            )
                        if topic_entries:
                            all_rising.append(pd.DataFrame(topic_entries))
            except Exception as topic_exc:  # noqa: BLE001
                if isinstance(topic_exc, IndexError):
                    print(f"    Info: related topics unavailable for '{kw}', continuing.")
                else:
                    print(f"    Warning: related topics skipped for '{kw}': {topic_exc}")
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, TooManyRequestsError):
                SCAN_RATE_LIMITED = True
            if not logged_error:
                logged_error = True
            print(f"    Warning: Error scanning '{kw}': {exc}")
            if not SCAN_RATE_LIMITED:
                time.sleep(5)

    if all_rising:
        return pd.concat(all_rising, ignore_index=True)
    return pd.DataFrame()


def compare_seeds_interest(pytrends: TrendReq, seed_keywords: list[str], category: int = 0) -> pd.DataFrame:
    global SCAN_RATE_LIMITED
    print("\n[3/4] Comparing seed keyword interest over time...")
    all_data = []

    for idx in range(0, len(seed_keywords), 5):
        if SCAN_RATE_LIMITED:
            print("  Info: Rate limit active, skipping seed comparison stage.")
            break
        batch = seed_keywords[idx : idx + 5]
        print(f"  Comparing batch: {batch}")
        try:
            pytrends.build_payload(batch, cat=category, timeframe="today 12-m", geo="US")
            time.sleep(RATE_LIMIT_SLEEP)

            interest = pytrends.interest_over_time()
            if not interest.empty:
                if "isPartial" in interest.columns:
                    interest = interest.drop(columns=["isPartial"])
                all_data.append(interest)

                for col in batch:
                    if col in interest.columns:
                        avg = interest[col].mean()
                        recent = interest[col].iloc[-4:].mean()
                        trend = "up" if recent > avg else "down_or_flat"
                        print(f"    {col}: avg={avg:.0f}, recent={recent:.0f} ({trend})")
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, TooManyRequestsError):
                SCAN_RATE_LIMITED = True
            print(f"    Warning: Error: {exc}")
            if not SCAN_RATE_LIMITED:
                time.sleep(5)

    if all_data:
        combined = pd.concat(all_data, axis=1)
        combined = combined.loc[:, ~combined.columns.duplicated()]
        return combined
    return pd.DataFrame()


def get_regional_opportunities(pytrends: TrendReq, seed_keywords: list[str], category: int = 0) -> pd.DataFrame:
    global SCAN_RATE_LIMITED
    print("\n[4/4] Scanning regional opportunities...")
    all_regional = []
    logged_error = False

    for kw in seed_keywords[:5]:
        if SCAN_RATE_LIMITED:
            print("  Info: Rate limit active, skipping regional stage.")
            break
        print(f"  Regional data for: {kw}")
        try:
            pytrends.build_payload([kw], cat=category, timeframe="today 12-m", geo="US")
            time.sleep(RATE_LIMIT_SLEEP)

            regional = pytrends.interest_by_region(
                resolution="REGION",
                inc_low_vol=True,
                inc_geo_code=True,
            )
            if not regional.empty:
                regional = regional.reset_index()
                regional["keyword"] = kw
                regional["scan_date"] = date.today().isoformat()
                regional = regional.sort_values(kw, ascending=False)
                all_regional.append(regional)
                top3 = regional.head(3)
                regions = ", ".join(top3["geoName"].tolist()) if "geoName" in top3.columns else "N/A"
                print(f"    Top regions: {regions}")
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, TooManyRequestsError):
                SCAN_RATE_LIMITED = True
            if not logged_error:
                logged_error = True
            print(f"    Warning: Error: {exc}")
            if not SCAN_RATE_LIMITED:
                time.sleep(5)

    if all_regional:
        return pd.concat(all_regional, ignore_index=True)
    return pd.DataFrame()


def append_to_scan_log(trending_df: pd.DataFrame, breakout_df: pd.DataFrame) -> None:
    log_path = os.path.join(OUTPUT_DIR, "scan_log.json")
    existing = []
    if os.path.exists(log_path):
        with open(log_path, "r", encoding="utf-8") as file:
            try:
                existing = json.load(file)
            except json.JSONDecodeError:
                existing = []

    if not breakout_df.empty and "type" in breakout_df.columns:
        breakout_keywords = breakout_df[breakout_df["type"] == "BREAKOUT"]["query"].dropna().astype(str).tolist()
        breakout_count = len(breakout_df[breakout_df["type"] == "BREAKOUT"])
        rising_count = len(breakout_df[breakout_df["type"].isin(["rising", "rising_topic"])])
    else:
        breakout_keywords = []
        breakout_count = 0
        rising_count = 0

    entry = {
        "scan_date": date.today().isoformat(),
        "trending_count": int(len(trending_df)) if not trending_df.empty else 0,
        "breakout_count": int(breakout_count),
        "rising_count": int(rising_count),
        "breakout_keywords": breakout_keywords,
    }
    existing.append(entry)

    with open(log_path, "w", encoding="utf-8") as file:
        json.dump(existing, file, indent=2)
    print(f"\n  Scan logged to {log_path}")


def find_consistent_risers(log_path: str | None = None) -> None:
    log_path = log_path or os.path.join(OUTPUT_DIR, "scan_log.json")
    if not os.path.exists(log_path):
        print("No scan log yet. Run a few weekly scans first.")
        return

    with open(log_path, "r", encoding="utf-8") as file:
        scans = json.load(file)

    if len(scans) < 2:
        print(f"Only {len(scans)} scan(s) logged. Need 2+ weeks of data to find patterns.")
        return

    keyword_counts: dict[str, int] = {}
    for scan in scans:
        for kw in scan.get("breakout_keywords", []):
            keyword_counts[kw] = keyword_counts.get(kw, 0) + 1

    consistent = sorted(keyword_counts.items(), key=lambda item: item[1], reverse=True)
    repeat_risers = [(kw, count) for kw, count in consistent if count >= 2]

    if repeat_risers:
        print("\nCONSISTENT RISERS (appeared in 2+ weekly scans):")
        print("=" * 60)
        for kw, count in repeat_risers:
            print(f"  {kw}: appeared {count}/{len(scans)} weeks")
        print("\nThese are stronger candidates for niche bets.")
    else:
        print("No repeat risers yet. Keep scanning weekly.")


def main() -> None:
    global SCAN_RATE_LIMITED
    SCAN_RATE_LIMITED = False
    parser = argparse.ArgumentParser(description="Niche Keyword Scanner")
    parser.add_argument(
        "--seeds",
        type=str,
        default="",
        help='Comma-separated seed keywords (e.g. "standing desk,posture corrector")',
    )
    parser.add_argument(
        "--category",
        type=str,
        default="all",
        choices=list(CATEGORIES.keys()),
        help="Google Trends category to filter by",
    )
    parser.add_argument(
        "--patterns",
        action="store_true",
        help="Analyze existing scan logs for consistent risers",
    )
    args = parser.parse_args()

    if args.patterns:
        find_consistent_risers()
        return

    if args.seeds:
        seed_keywords = [seed.strip() for seed in args.seeds.split(",") if seed.strip()]
    else:
        seed_keywords = [
            "how to fix",
            "best tool for",
            "alternative to",
            "is it worth",
            "how to start",
        ]
        print("No seeds provided. Using default exploratory seeds.")
        print("For better results, pass your own: --seeds 'your keyword,another one'")

    category_id = CATEGORIES.get(args.category, 0)
    today = date.today().isoformat()

    print("=" * 60)
    print(f"  NICHE KEYWORD SCANNER - {today}")
    print(f"  Category: {args.category} (id={category_id})")
    print(f"  Seeds: {seed_keywords}")
    print("=" * 60)

    pytrends = init_pytrends()

    trending_df = get_trending_searches(pytrends)
    if not trending_df.empty:
        path = os.path.join(OUTPUT_DIR, f"trending_searches_{today}.csv")
        trending_df.to_csv(path, index=False)
        print(f"  Saved: {path}")

    breakout_df = get_breakout_queries(pytrends, seed_keywords, category_id)
    if not breakout_df.empty:
        path = os.path.join(OUTPUT_DIR, f"breakout_queries_{today}.csv")
        breakout_df.to_csv(path, index=False)
        print(f"  Saved: {path}")

        breakouts = breakout_df[breakout_df["type"] == "BREAKOUT"]
        if not breakouts.empty:
            print("\n  BREAKOUT TERMS (5000%+ growth):")
            for _, row in breakouts.iterrows():
                print(f"    - {row['query']} (from seed: {row['seed_keyword']})")

    comparison_df = compare_seeds_interest(pytrends, seed_keywords, category_id)
    if not comparison_df.empty:
        path = os.path.join(OUTPUT_DIR, f"seed_comparison_{today}.csv")
        comparison_df.to_csv(path)
        print(f"  Saved: {path}")

    regional_df = get_regional_opportunities(pytrends, seed_keywords, category_id)
    if not regional_df.empty:
        path = os.path.join(OUTPUT_DIR, f"regional_opportunities_{today}.csv")
        regional_df.to_csv(path, index=False)
        print(f"  Saved: {path}")

    append_to_scan_log(trending_df, breakout_df)
    if SCAN_RATE_LIMITED:
        print("  Info: Google Trends rate-limited this run (HTTP 429).")
        print("  Info: Retry later or with fewer seeds to improve success odds.")

    print("\n" + "=" * 60)
    print("  SCAN COMPLETE")
    print(f"  All outputs in: {OUTPUT_DIR}/")
    print("  Run weekly, then: python keyword_scanner.py --patterns")
    print("=" * 60)


if __name__ == "__main__":
    main()
