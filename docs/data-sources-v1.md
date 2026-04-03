# Data Sources (V1 Free-First)

## Core Sources

### Google Trends via `keyword_scanner.py`
- Daily trending terms
- Rising and breakout related queries
- 12-month seed comparison
- Regional interest by seed

### Local scan history (`output/scan_log.json`)
- Weekly recurrence and consistency tracking
- Basis for pattern detection

### Optional Google Search Console API
- Real site query impressions/clicks/CTR/position
- Best used if you own verified sites in your target niche

## Source Limits

- Google Trends values are relative and sampling-based.
- Breakout labels are directional signals, not guaranteed long-term demand.
- Search Console only includes properties you control.

## Why This Stack Works for V1

- No paid dependency required.
- Fast weekly execution.
- Enough signal to identify promising niches before spending on premium tools.
