from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.data.repository import KeywordRepository


st.set_page_config(page_title="Consumer Trend Analyzer", layout="wide")
st.title("Consumer Trend Analyzer")
st.caption("Free-first niche keyword research dashboard")

repo = KeywordRepository(Path("data") / "keyword_research.db")
latest_scan = repo.get_latest_scan_date()

if latest_scan is None:
    st.warning("No ingested scan data yet. Run `python scripts/run_scan.py` first.")

page = st.sidebar.selectbox("Page", ["Overview", "Breakouts", "Regional", "Patterns"])
summary = repo.get_scan_summary(limit=26)


def show_overview() -> None:
    st.subheader("Overview")
    if summary.empty:
        st.info("No scan summaries yet.")
        return

    latest = summary.iloc[0]
    c1, c2, c3 = st.columns(3)
    c1.metric("Latest Scan Date", latest["scan_date"])
    c2.metric("Breakout Queries", int(latest["breakout_count"]))
    c3.metric("Trending Terms", int(latest["trending_count"]))

    chart_df = summary.sort_values("scan_date")
    fig = px.line(chart_df, x="scan_date", y=["breakout_count", "rising_count"], markers=True)
    fig.update_layout(legend_title_text="Signal Type", xaxis_title="Scan Date", yaxis_title="Count")
    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(summary, use_container_width=True, hide_index=True)


def show_breakouts() -> None:
    st.subheader("Breakout Terms")
    if latest_scan is None:
        return

    only_breakout = st.toggle("Only BREAKOUT terms", value=True)
    rows = repo.get_breakouts(scan_date=latest_scan, only_breakout=only_breakout)
    if rows.empty:
        st.info("No breakout records for selected filters.")
        return

    seeds = sorted([seed for seed in rows["seed_keyword"].dropna().unique().tolist() if seed and seed != "nan"])
    seed = st.selectbox("Seed filter", ["All"] + seeds)
    if seed != "All":
        rows = rows[rows["seed_keyword"] == seed]

    rows = rows.sort_values(["value_num", "query"], ascending=[False, True])
    st.dataframe(rows, use_container_width=True, hide_index=True)

    topn = st.slider("Top terms in chart", min_value=5, max_value=30, value=15, step=1)
    chart_df = rows.head(topn).copy()
    fig = px.bar(chart_df, x="value_num", y="query", color="type", orientation="h")
    fig.update_layout(xaxis_title="Growth score", yaxis_title="Query")
    st.plotly_chart(fig, use_container_width=True)


def show_regional() -> None:
    st.subheader("Regional Opportunities")
    if latest_scan is None:
        return

    rows = repo.get_regional(scan_date=latest_scan)
    if rows.empty:
        st.info("No regional data found for latest scan.")
        return

    keywords = sorted(rows["keyword"].dropna().unique().tolist())
    selected_keyword = st.selectbox("Keyword", keywords)
    filtered = rows[rows["keyword"] == selected_keyword].sort_values("interest", ascending=False)

    st.dataframe(filtered, use_container_width=True, hide_index=True)
    fig = px.bar(filtered.head(20), x="interest", y="region", orientation="h")
    fig.update_layout(xaxis_title="Interest", yaxis_title="Region")
    st.plotly_chart(fig, use_container_width=True)


def show_patterns() -> None:
    st.subheader("Consistent Risers")
    min_weeks = st.slider("Minimum weeks seen", min_value=2, max_value=8, value=2, step=1)
    rows = repo.get_consistent_risers(min_weeks=min_weeks)
    if rows.empty:
        st.info("No recurring risers yet. Run weekly scans over multiple weeks.")
        return

    st.dataframe(rows, use_container_width=True, hide_index=True)

    chart_df = rows.sort_values("weeks_seen", ascending=False).head(25)
    fig = px.scatter(
        chart_df,
        x="avg_growth",
        y="weeks_seen",
        size="breakout_hits",
        hover_name="keyword",
        title="Consistency vs Growth",
    )
    fig.update_layout(xaxis_title="Average growth", yaxis_title="Weeks seen")
    st.plotly_chart(fig, use_container_width=True)

    snapshot = repo.get_latest_snapshot()
    st.markdown("#### Latest Opportunity Snapshot")
    if snapshot.empty:
        st.caption("No scored snapshot yet. Run `python scripts/build_weekly_snapshot.py`.")
    else:
        st.dataframe(snapshot.sort_values("opportunity_score", ascending=False), use_container_width=True, hide_index=True)


if page == "Overview":
    show_overview()
elif page == "Breakouts":
    show_breakouts()
elif page == "Regional":
    show_regional()
else:
    show_patterns()
