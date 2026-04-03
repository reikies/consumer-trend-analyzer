from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pandas as pd

try:
    from pytrends.request import TrendReq
except ImportError:  # pragma: no cover - optional runtime dependency
    TrendReq = None  # type: ignore[assignment]


@dataclass
class TrendsConnectorConfig:
    locale: str = "en-US"
    timezone_offset_minutes: int = 360
    retries: int = 3
    backoff_factor: float = 1.0


class TrendsConnector:
    """Thin connector so scanner/dashboard can swap providers later."""

    def __init__(self, config: TrendsConnectorConfig | None = None) -> None:
        self.config = config or TrendsConnectorConfig()
        if TrendReq is None:
            raise RuntimeError("pytrends is not installed. Install requirements to use TrendsConnector.")
        self.client = TrendReq(
            hl=self.config.locale,
            tz=self.config.timezone_offset_minutes,
            retries=self.config.retries,
            backoff_factor=self.config.backoff_factor,
            timeout=(10, 25),
        )

    def get_daily_trending(self, region: str = "united_states") -> pd.DataFrame:
        df = self.client.trending_searches(pn=region)
        df.columns = ["keyword"]
        return df

    def get_related_rising(self, seed: str, timeframe: str = "today 12-m", geo: str = "US", category: int = 0) -> pd.DataFrame:
        self.client.build_payload([seed], cat=category, timeframe=timeframe, geo=geo)
        related = self.client.related_queries()
        if seed not in related or related[seed]["rising"] is None:
            return pd.DataFrame(columns=["query", "value"])
        return related[seed]["rising"].copy()

    def compare_interest(self, seeds: Iterable[str], timeframe: str = "today 12-m", geo: str = "US", category: int = 0) -> pd.DataFrame:
        seeds_list = [seed for seed in seeds if seed]
        if not seeds_list:
            return pd.DataFrame()
        self.client.build_payload(seeds_list, cat=category, timeframe=timeframe, geo=geo)
        df = self.client.interest_over_time()
        if "isPartial" in df.columns:
            df = df.drop(columns=["isPartial"])
        return df
