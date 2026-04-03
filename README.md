# Consumer Trend Analyzer

Social-first trend dashboard for Instagram, TikTok, and X with today/week/month views.

## Why This Exists

This project helps you:

1. See what is trending right now across IG/TT/X.
2. Compare short-term spikes vs. trends that persist over week/month windows.
3. Decide what to build based on live market attention.

## Quickstart

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Fetch social trend snapshot:

```bash
python scripts/fetch_social_trends.py --limit 50
```

3. Launch the dashboard:

```bash
python scripts/run_dashboard.py
```

4. Use sidebar controls:

```bash
# Timeframe: Today / Week / Month
# Fetch Latest Trends button for fresh data
```

## Core Commands (Social Radar)

```bash
python scripts/fetch_social_trends.py --limit 50
python scripts/run_dashboard.py
python -m streamlit run app.py
```

## Documentation

- [Weekly operations](docs/weekly-operations.md)
- [Data sources for v1](docs/data-sources-v1.md)

## Project Layout

- `app.py`: IG/TT/X social trend dashboard.
- `scripts/fetch_social_trends.py`: fetch and persist snapshot history.
- `scripts/run_dashboard.py`: dashboard launcher.
- `src/data/social_trend_radar.py`: social data collectors + aggregations.
- `data/social_trends_history.csv`: rolling trend history.
