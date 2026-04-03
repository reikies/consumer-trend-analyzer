# Weekly Operations

## Weekly Ritual (15-20 minutes)

1. Run the scanner with your current seed list.
2. Ingest results into SQLite.
3. Build the weekly scored snapshot.
4. Review dashboard pages in order: Overview -> Breakouts -> Regional -> Patterns.
5. Save 1-3 niche candidates and defer channel choice until after validation.

## Commands

```bash
python scripts/run_scan.py --seeds "your,seed,keywords,here" --category health
python scripts/build_weekly_snapshot.py --min-weeks 2
streamlit run app.py
```

## What to Look For

- Breakout terms that also recur across weeks.
- Regions where a topic has strong interest concentration.
- Terms with intent modifiers that suggest purchase-ready traffic.

## Escalation Path

Once a niche repeatedly ranks high in the snapshot:

1. Validate pain and language on Reddit/X.
2. Validate monetization via CPC/advertiser checks.
3. Select distribution channel based on audience behavior.
