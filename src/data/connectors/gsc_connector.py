from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class GSCQueryConfig:
    site_url: str
    start_date: str
    end_date: str
    dimensions: tuple[str, ...] = ("query", "country", "device")
    row_limit: int = 25000


class GSCConnector:
    """
    Optional connector for Google Search Console Search Analytics API.

    This is intentionally lightweight for v1:
    - Keeps dashboard architecture ready for owned-site query enrichment.
    - Avoids hard dependency on Google client libraries unless needed.
    """

    def __init__(self, service: object | None = None) -> None:
        self.service = service

    def is_configured(self) -> bool:
        return self.service is not None

    def query_search_analytics(self, config: GSCQueryConfig) -> pd.DataFrame:
        if self.service is None:
            raise RuntimeError(
                "GSC service client is not configured. "
                "Inject an authenticated googleapiclient Search Console service."
            )

        request = {
            "startDate": config.start_date,
            "endDate": config.end_date,
            "dimensions": list(config.dimensions),
            "rowLimit": config.row_limit,
        }
        response = (
            self.service.searchanalytics()
            .query(siteUrl=config.site_url, body=request)
            .execute()
        )

        rows = response.get("rows", [])
        if not rows:
            return pd.DataFrame()

        records = []
        for row in rows:
            keys = row.get("keys", [])
            record = {config.dimensions[idx]: value for idx, value in enumerate(keys)}
            record["clicks"] = row.get("clicks", 0)
            record["impressions"] = row.get("impressions", 0)
            record["ctr"] = row.get("ctr", 0.0)
            record["position"] = row.get("position", 0.0)
            records.append(record)
        return pd.DataFrame.from_records(records)
