from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd

DEFAULT_DB_PATH = Path("data") / "keyword_research.db"


class KeywordRepository:
    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS scans (
                    scan_date TEXT PRIMARY KEY,
                    trending_count INTEGER DEFAULT 0,
                    breakout_count INTEGER DEFAULT 0,
                    rising_count INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS trending_searches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_date TEXT NOT NULL,
                    keyword TEXT NOT NULL,
                    source TEXT
                );

                CREATE TABLE IF NOT EXISTS breakout_queries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_date TEXT NOT NULL,
                    seed_keyword TEXT,
                    query TEXT NOT NULL,
                    value_raw TEXT,
                    value_num INTEGER DEFAULT 0,
                    type TEXT
                );

                CREATE TABLE IF NOT EXISTS seed_interest (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_date TEXT NOT NULL,
                    period_date TEXT NOT NULL,
                    keyword TEXT NOT NULL,
                    interest INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS regional_interest (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_date TEXT NOT NULL,
                    keyword TEXT NOT NULL,
                    region TEXT NOT NULL,
                    geo_code TEXT,
                    interest INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS weekly_snapshot (
                    snapshot_date TEXT NOT NULL,
                    keyword TEXT NOT NULL,
                    weeks_seen INTEGER DEFAULT 0,
                    appearances INTEGER DEFAULT 0,
                    breakout_hits INTEGER DEFAULT 0,
                    avg_growth REAL DEFAULT 0.0,
                    intent_score REAL DEFAULT 0.0,
                    opportunity_score REAL DEFAULT 0.0,
                    last_seen_date TEXT,
                    PRIMARY KEY (snapshot_date, keyword)
                );
                """
            )

    def ingest_for_date(self, scan_date: str, output_dir: Path | str = "output") -> None:
        output_dir = Path(output_dir)
        trending_path = output_dir / f"trending_searches_{scan_date}.csv"
        breakout_path = output_dir / f"breakout_queries_{scan_date}.csv"
        comparison_path = output_dir / f"seed_comparison_{scan_date}.csv"
        regional_path = output_dir / f"regional_opportunities_{scan_date}.csv"

        trending_count = self._ingest_trending(trending_path, scan_date)
        breakout_counts = self._ingest_breakouts(breakout_path, scan_date)
        self._ingest_seed_interest(comparison_path, scan_date)
        self._ingest_regional(regional_path, scan_date)
        self.upsert_scan_summary(
            scan_date=scan_date,
            trending_count=trending_count,
            breakout_count=breakout_counts["breakout_count"],
            rising_count=breakout_counts["rising_count"],
        )

    def _clear_scan_date(self, conn: sqlite3.Connection, table: str, scan_date: str) -> None:
        conn.execute(f"DELETE FROM {table} WHERE scan_date = ?", (scan_date,))

    def _ingest_trending(self, path: Path, scan_date: str) -> int:
        if not path.exists():
            return 0
        df = pd.read_csv(path)
        if df.empty:
            return 0
        keep_cols = ["keyword", "source"]
        for col in keep_cols:
            if col not in df.columns:
                df[col] = None
        rows = df[keep_cols].copy()
        rows["scan_date"] = scan_date

        with self._connect() as conn:
            self._clear_scan_date(conn, "trending_searches", scan_date)
            rows.to_sql("trending_searches", conn, if_exists="append", index=False)
        return int(len(rows))

    def _ingest_breakouts(self, path: Path, scan_date: str) -> dict[str, int]:
        if not path.exists():
            return {"breakout_count": 0, "rising_count": 0}
        df = pd.read_csv(path)
        if df.empty:
            return {"breakout_count": 0, "rising_count": 0}

        if "value_num" not in df.columns:
            df["value_num"] = pd.to_numeric(df.get("value"), errors="coerce").fillna(0).astype(int)
        if "seed_keyword" not in df.columns:
            df["seed_keyword"] = None
        if "type" not in df.columns:
            df["type"] = "rising"

        seed_values = df["seed_keyword"].apply(lambda value: None if pd.isna(value) else str(value))

        rows = pd.DataFrame(
            {
                "scan_date": scan_date,
                "seed_keyword": seed_values,
                "query": df["query"].astype(str),
                "value_raw": df.get("value", df["value_num"]).astype(str),
                "value_num": pd.to_numeric(df["value_num"], errors="coerce").fillna(0).astype(int),
                "type": df["type"].astype(str),
            }
        )

        with self._connect() as conn:
            self._clear_scan_date(conn, "breakout_queries", scan_date)
            rows.to_sql("breakout_queries", conn, if_exists="append", index=False)

        breakout_count = int((rows["type"] == "BREAKOUT").sum())
        rising_count = int((rows["type"] != "BREAKOUT").sum())
        return {"breakout_count": breakout_count, "rising_count": rising_count}

    def _ingest_seed_interest(self, path: Path, scan_date: str) -> int:
        if not path.exists():
            return 0
        df = pd.read_csv(path)
        if df.empty:
            return 0

        if "date" in df.columns:
            date_col = "date"
        elif df.columns[0].lower().startswith("unnamed"):
            date_col = df.columns[0]
            df = df.rename(columns={date_col: "date"})
            date_col = "date"
        else:
            return 0

        melt_cols = [col for col in df.columns if col != date_col]
        long_df = df.melt(id_vars=[date_col], value_vars=melt_cols, var_name="keyword", value_name="interest")
        long_df["scan_date"] = scan_date
        long_df["period_date"] = long_df[date_col].astype(str)
        long_df["interest"] = pd.to_numeric(long_df["interest"], errors="coerce").fillna(0).astype(int)
        rows = long_df[["scan_date", "period_date", "keyword", "interest"]]

        with self._connect() as conn:
            self._clear_scan_date(conn, "seed_interest", scan_date)
            rows.to_sql("seed_interest", conn, if_exists="append", index=False)
        return int(len(rows))

    def _ingest_regional(self, path: Path, scan_date: str) -> int:
        if not path.exists():
            return 0
        df = pd.read_csv(path)
        if df.empty:
            return 0

        region_col = "geoName" if "geoName" in df.columns else "region"
        code_col = "geoCode" if "geoCode" in df.columns else None
        keyword_col = "keyword" if "keyword" in df.columns else None
        if keyword_col is None:
            return 0

        measure_candidates = [col for col in df.columns if col not in [region_col, code_col, keyword_col, "scan_date"]]
        # Pick the first numeric-looking column as interest if available.
        if not measure_candidates:
            return 0
        measure_col = measure_candidates[0]
        for candidate in measure_candidates:
            if pd.api.types.is_numeric_dtype(df[candidate]):
                measure_col = candidate
                break

        rows = pd.DataFrame(
            {
                "scan_date": scan_date,
                "keyword": df[keyword_col].astype(str),
                "region": df[region_col].astype(str),
                "geo_code": df[code_col].astype(str) if code_col else None,
                "interest": pd.to_numeric(df[measure_col], errors="coerce").fillna(0).astype(int),
            }
        )

        with self._connect() as conn:
            self._clear_scan_date(conn, "regional_interest", scan_date)
            rows.to_sql("regional_interest", conn, if_exists="append", index=False)
        return int(len(rows))

    def upsert_scan_summary(self, scan_date: str, trending_count: int, breakout_count: int, rising_count: int) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO scans (scan_date, trending_count, breakout_count, rising_count)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(scan_date) DO UPDATE SET
                    trending_count=excluded.trending_count,
                    breakout_count=excluded.breakout_count,
                    rising_count=excluded.rising_count
                """,
                (scan_date, trending_count, breakout_count, rising_count),
            )

    def get_latest_scan_date(self) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT scan_date FROM scans ORDER BY scan_date DESC LIMIT 1").fetchone()
        return row["scan_date"] if row else None

    def get_scan_summary(self, limit: int = 12) -> pd.DataFrame:
        with self._connect() as conn:
            return pd.read_sql_query(
                "SELECT scan_date, trending_count, breakout_count, rising_count FROM scans ORDER BY scan_date DESC LIMIT ?",
                conn,
                params=(limit,),
            )

    def get_breakouts(self, scan_date: str | None = None, only_breakout: bool = False) -> pd.DataFrame:
        base = "SELECT scan_date, seed_keyword, query, value_num, type FROM breakout_queries"
        clauses = []
        params: list[object] = []
        if scan_date:
            clauses.append("scan_date = ?")
            params.append(scan_date)
        if only_breakout:
            clauses.append("type = 'BREAKOUT'")
        query = f"{base} {'WHERE ' + ' AND '.join(clauses) if clauses else ''} ORDER BY value_num DESC, query ASC"
        with self._connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_regional(self, scan_date: str | None = None) -> pd.DataFrame:
        query = "SELECT scan_date, keyword, region, geo_code, interest FROM regional_interest"
        params: list[object] = []
        if scan_date:
            query += " WHERE scan_date = ?"
            params.append(scan_date)
        query += " ORDER BY interest DESC, region ASC"
        with self._connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_consistent_risers(self, min_weeks: int = 2) -> pd.DataFrame:
        with self._connect() as conn:
            return pd.read_sql_query(
                """
                SELECT
                    query AS keyword,
                    COUNT(*) AS appearances,
                    COUNT(DISTINCT scan_date) AS weeks_seen,
                    SUM(CASE WHEN type = 'BREAKOUT' THEN 1 ELSE 0 END) AS breakout_hits,
                    AVG(value_num) AS avg_growth,
                    MAX(scan_date) AS last_seen_date
                FROM breakout_queries
                GROUP BY query
                HAVING COUNT(DISTINCT scan_date) >= ?
                ORDER BY weeks_seen DESC, breakout_hits DESC, avg_growth DESC
                """,
                conn,
                params=(min_weeks,),
            )

    def write_weekly_snapshot(self, snapshot_date: str, snapshot_df: pd.DataFrame) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM weekly_snapshot WHERE snapshot_date = ?", (snapshot_date,))
            if not snapshot_df.empty:
                snapshot_df.to_sql("weekly_snapshot", conn, if_exists="append", index=False)

    def get_latest_snapshot(self) -> pd.DataFrame:
        with self._connect() as conn:
            row = conn.execute("SELECT snapshot_date FROM weekly_snapshot ORDER BY snapshot_date DESC LIMIT 1").fetchone()
            if not row:
                return pd.DataFrame()
            snapshot_date = row["snapshot_date"]
            return pd.read_sql_query(
                """
                SELECT
                    snapshot_date,
                    keyword,
                    weeks_seen,
                    appearances,
                    breakout_hits,
                    avg_growth,
                    intent_score,
                    opportunity_score,
                    last_seen_date
                FROM weekly_snapshot
                WHERE snapshot_date = ?
                ORDER BY opportunity_score DESC, weeks_seen DESC
                """,
                conn,
                params=(snapshot_date,),
            )

    @staticmethod
    def today() -> str:
        return date.today().isoformat()
