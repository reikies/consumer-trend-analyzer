from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

HISTORY_PATH = Path("data") / "social_trends_history.csv"

X_SOURCE_URL = "https://trends24.in/united-states/"
TIKTOK_SOURCE_URL = "https://ads.tiktok.com/business/creativecenter/inspiration/popular/hashtag/pc/en"
INSTAGRAM_SOURCE_URL = "https://tophashtags.net/trending-instagram-hashtags/"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


def _get_html(url: str) -> str:
    response = requests.get(url, timeout=25, headers={"User-Agent": USER_AGENT})
    response.raise_for_status()
    return response.text


def _parse_abbrev_number(raw: str) -> float:
    text = (raw or "").strip().lower().replace(",", "")
    if not text:
        return 0.0
    multiplier = 1.0
    if text.endswith("k"):
        multiplier = 1_000.0
        text = text[:-1]
    elif text.endswith("m"):
        multiplier = 1_000_000.0
        text = text[:-1]
    elif text.endswith("b"):
        multiplier = 1_000_000_000.0
        text = text[:-1]
    try:
        return float(text) * multiplier
    except ValueError:
        return 0.0


def _extract_next_data_json(html: str) -> dict[str, Any]:
    marker = "__NEXT_DATA__"
    idx = html.find(marker)
    if idx == -1:
        return {}
    script_start = html.rfind("<script", 0, idx)
    data_start = html.find(">", script_start) + 1
    data_end = html.find("</script>", data_start)
    if script_start == -1 or data_start <= 0 or data_end == -1:
        return {}
    raw = html[data_start:data_end]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def fetch_x_trends(limit: int = 50) -> pd.DataFrame:
    html = _get_html(X_SOURCE_URL)
    container_pattern = re.compile(
        r'<div class=list-container><h3 class=title data-timestamp=(?P<ts>[\d.]+)>.*?</h3><ol class=trend-card__list>(?P<list>.*?)</ol>',
        re.S,
    )
    trend_pattern = re.compile(r'<a href="(?P<url>[^"]+)" class=trend-link>(?P<trend>.*?)</a>')

    score_map: dict[str, float] = {}
    mentions_map: dict[str, int] = {}
    url_map: dict[str, str] = {}
    latest_rank_map: dict[str, int] = {}

    containers = list(container_pattern.finditer(html))
    for c_idx, match in enumerate(containers):
        list_html = match.group("list")
        trends = trend_pattern.findall(list_html)
        for rank, (url, trend_html) in enumerate(trends, start=1):
            trend = re.sub(r"<.*?>", "", trend_html).strip()
            if not trend:
                continue
            points = max(0, 101 - rank)
            score_map[trend] = score_map.get(trend, 0.0) + points
            mentions_map[trend] = mentions_map.get(trend, 0) + 1
            url_map[trend] = url
            if c_idx == 0:
                latest_rank_map[trend] = rank

    rows = []
    for trend, score in score_map.items():
        rows.append(
            {
                "platform": "X",
                "trend": trend,
                "rank": latest_rank_map.get(trend, 999),
                "score": score,
                "support_metric": float(mentions_map.get(trend, 0)),
                "support_metric_label": "timeline_mentions_24h",
                "source_url": url_map.get(trend, X_SOURCE_URL),
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values(["score", "rank"], ascending=[False, True]).head(limit).reset_index(drop=True)
    return df


def fetch_tiktok_trends(limit: int = 50) -> pd.DataFrame:
    html = _get_html(TIKTOK_SOURCE_URL)
    next_data = _extract_next_data_json(html)
    if not next_data:
        return pd.DataFrame()

    queries = (
        next_data.get("props", {})
        .get("pageProps", {})
        .get("dehydratedState", {})
        .get("queries", [])
    )
    trend_query = None
    for query in queries:
        key = query.get("queryKey")
        if (
            isinstance(key, list)
            and len(key) >= 3
            and key[0] == "trend"
            and key[1] == "hashtag"
            and key[2] == "list"
        ):
            trend_query = query
            break

    if trend_query is None:
        return pd.DataFrame()

    pages = trend_query.get("state", {}).get("data", {}).get("pages", [])
    items: list[dict[str, Any]] = []
    for page in pages:
        items.extend(page.get("list", []))

    rows = []
    for item in items:
        name = str(item.get("hashtagName", "")).strip()
        if not name:
            continue
        trend = name if name.startswith("#") else f"#{name}"
        slug = re.sub(r"[^a-z0-9_]+", "", name.lower())
        rows.append(
            {
                "platform": "TikTok",
                "trend": trend,
                "rank": int(item.get("rank", 999)),
                "score": float(item.get("videoViews", 0) or 0),
                "support_metric": float(item.get("publishCnt", 0) or 0),
                "support_metric_label": "publish_count_7d",
                "source_url": f"https://ads.tiktok.com/business/creativecenter/hashtag/{slug}?countryCode=&period=7"
                if slug
                else TIKTOK_SOURCE_URL,
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values(["rank", "score"], ascending=[True, False]).head(limit).reset_index(drop=True)
    return df


def fetch_instagram_trends(limit: int = 50) -> pd.DataFrame:
    html = _get_html(INSTAGRAM_SOURCE_URL)
    pattern = re.compile(
        r"<li><span class=rank>(?P<rank>\d+)</span>\s*<span class=hashtag>(?P<trend>#[^<]+)</span>\s*<span class=post-count>(?P<count>[^<]+)</span>",
        re.S,
    )

    rows = []
    for match in pattern.finditer(html):
        trend = match.group("trend").strip()
        rows.append(
            {
                "platform": "Instagram",
                "trend": trend,
                "rank": int(match.group("rank")),
                "score": _parse_abbrev_number(match.group("count")),
                "support_metric": _parse_abbrev_number(match.group("count")),
                "support_metric_label": "posts_last_24h",
                "source_url": INSTAGRAM_SOURCE_URL,
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values(["rank", "score"], ascending=[True, False]).head(limit).reset_index(drop=True)
    return df


def fetch_all_platforms(limit_per_platform: int = 50) -> pd.DataFrame:
    frames = []
    for fetcher in [fetch_x_trends, fetch_tiktok_trends, fetch_instagram_trends]:
        try:
            frame = fetcher(limit=limit_per_platform)
            if not frame.empty:
                frames.append(frame)
        except Exception:
            continue

    if not frames:
        return pd.DataFrame(
            columns=[
                "platform",
                "trend",
                "rank",
                "score",
                "support_metric",
                "support_metric_label",
                "source_url",
                "snapshot_date",
                "snapshot_ts",
            ]
        )

    combined = pd.concat(frames, ignore_index=True)
    snapshot_ts = datetime.now(timezone.utc).isoformat()
    snapshot_date = datetime.now(timezone.utc).date().isoformat()
    combined["snapshot_ts"] = snapshot_ts
    combined["snapshot_date"] = snapshot_date
    return combined


def append_history(snapshot_df: pd.DataFrame, path: Path = HISTORY_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if snapshot_df.empty:
        return

    if path.exists():
        existing = pd.read_csv(path)
        merged = pd.concat([existing, snapshot_df], ignore_index=True)
    else:
        merged = snapshot_df.copy()

    merged = merged.drop_duplicates(subset=["snapshot_date", "platform", "trend"], keep="last")
    merged = merged.sort_values(["snapshot_date", "platform", "rank"], ascending=[False, True, True])
    merged.to_csv(path, index=False)


def load_history(path: Path = HISTORY_PATH) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    if df.empty:
        return df
    if "snapshot_date" in df.columns:
        df["snapshot_date"] = pd.to_datetime(df["snapshot_date"], errors="coerce").dt.date
    return df


def latest_snapshot(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    max_date = df["snapshot_date"].max()
    latest = df[df["snapshot_date"] == max_date].copy()
    return latest.sort_values(["platform", "rank", "score"], ascending=[True, True, False]).reset_index(drop=True)


def aggregate_for_window(df: pd.DataFrame, days: int) -> pd.DataFrame:
    if df.empty:
        return df
    max_date = df["snapshot_date"].max()
    cutoff = max_date - timedelta(days=days - 1)
    scoped = df[df["snapshot_date"] >= cutoff].copy()
    if scoped.empty:
        return scoped

    grouped = (
        scoped.groupby(["platform", "trend"], as_index=False)
        .agg(
            days_seen=("snapshot_date", "nunique"),
            avg_rank=("rank", "mean"),
            best_rank=("rank", "min"),
            avg_score=("score", "mean"),
            peak_score=("score", "max"),
            latest_snapshot=("snapshot_date", "max"),
            source_url=("source_url", "first"),
            support_metric_label=("support_metric_label", "first"),
        )
    )
    grouped["avg_rank"] = grouped["avg_rank"].round(2)
    grouped["avg_score"] = grouped["avg_score"].round(2)
    grouped["peak_score"] = grouped["peak_score"].round(2)
    grouped = grouped.sort_values(
        ["platform", "days_seen", "avg_rank", "peak_score"],
        ascending=[True, False, True, False],
    ).reset_index(drop=True)
    return grouped
