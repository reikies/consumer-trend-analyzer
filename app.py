from __future__ import annotations

from pathlib import Path

import plotly.express as px
import streamlit as st

from src.data.social_trend_radar import (
    append_history,
    aggregate_for_window,
    fetch_all_platforms,
    latest_snapshot,
    load_history,
)


st.set_page_config(page_title="Social Trend Radar", layout="wide")
st.title("Social Trend Radar")
st.caption("Top trends from Instagram, TikTok, and X to decide what to build next")

history_path = Path("data") / "social_trends_history.csv"

with st.sidebar:
    st.header("Controls")
    timeframe = st.selectbox("Timeframe", ["Today", "Week", "Month"], index=0)
    top_n = st.slider("Top N", min_value=10, max_value=100, value=30, step=5)
    if st.button("Fetch Latest Trends", use_container_width=True):
        with st.spinner("Fetching latest trends from IG/TikTok/X..."):
            snapshot_df = fetch_all_platforms(limit_per_platform=top_n)
            append_history(snapshot_df, path=history_path)
        st.success("Latest snapshot saved.")
        st.rerun()

history = load_history(path=history_path)

if history.empty:
    st.warning("No social trend history yet. Click `Fetch Latest Trends` in the sidebar.")
    st.stop()

latest = latest_snapshot(history)
latest_date = latest["snapshot_date"].max() if not latest.empty else None

if timeframe == "Today":
    scoped = latest.copy()
elif timeframe == "Week":
    scoped = aggregate_for_window(history, days=7)
else:
    scoped = aggregate_for_window(history, days=30)

if scoped.empty:
    st.info("No data for selected timeframe.")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Latest Snapshot Date", str(latest_date))
c2.metric("Platforms", int(scoped["platform"].nunique()))
c3.metric("Unique Trends", int(scoped["trend"].nunique()))
c4.metric("Rows", int(len(scoped)))

st.markdown("### Cross-Platform Leaderboard")
if timeframe == "Today":
    leaderboard = scoped.sort_values(["rank", "score"], ascending=[True, False]).head(top_n)
    leaderboard_view = leaderboard[
        ["platform", "trend", "rank", "score", "support_metric", "support_metric_label", "source_url"]
    ]
else:
    leaderboard = scoped.sort_values(
        ["days_seen", "avg_rank", "peak_score"],
        ascending=[False, True, False],
    ).head(top_n)
    leaderboard_view = leaderboard[
        ["platform", "trend", "days_seen", "avg_rank", "best_rank", "peak_score", "source_url"]
    ]
st.dataframe(leaderboard_view, use_container_width=True, hide_index=True)

tabs = st.tabs(["Instagram", "TikTok", "X"])
for platform, tab in zip(["Instagram", "TikTok", "X"], tabs):
    with tab:
        platform_df = scoped[scoped["platform"] == platform].copy()
        if platform_df.empty:
            st.info(f"No {platform} data for this timeframe.")
            continue

        if timeframe == "Today":
            platform_df = platform_df.sort_values(["rank", "score"], ascending=[True, False]).head(top_n)
            st.dataframe(
                platform_df[
                    ["trend", "rank", "score", "support_metric", "support_metric_label", "source_url"]
                ],
                use_container_width=True,
                hide_index=True,
            )
            chart_df = platform_df.head(min(top_n, 20))
            fig = px.bar(chart_df, x="score", y="trend", orientation="h", title=f"{platform} Top Trends ({timeframe})")
            st.plotly_chart(fig, use_container_width=True)
        else:
            platform_df = platform_df.sort_values(
                ["days_seen", "avg_rank", "peak_score"],
                ascending=[False, True, False],
            ).head(top_n)
            st.dataframe(
                platform_df[
                    ["trend", "days_seen", "avg_rank", "best_rank", "avg_score", "peak_score", "source_url"]
                ],
                use_container_width=True,
                hide_index=True,
            )
            chart_df = platform_df.head(min(top_n, 20))
            fig = px.bar(
                chart_df,
                x="days_seen",
                y="trend",
                orientation="h",
                title=f"{platform} Most Persistent Trends ({timeframe})",
            )
            st.plotly_chart(fig, use_container_width=True)

st.markdown("### Build Decision Shortcut")
st.caption(
    "Pick trends that are top-ranked today and also persist in week/month views. "
    "That balance usually gives better odds than chasing one-off spikes."
)
