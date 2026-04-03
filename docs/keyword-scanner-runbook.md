# Keyword Scanner Runbook

## Install

```bash
pip install -r requirements.txt
```

## Commands

```bash
python keyword_scanner.py
python keyword_scanner.py --seeds "kw1,kw2,kw3"
python keyword_scanner.py --category health
python keyword_scanner.py --patterns
```

## Categories

`all, business, health, beauty, fitness, food, finance, technology, real_estate, shopping, travel, pets, autos, education, jobs, home_garden, sports`

## Output Files

- `output/trending_searches_YYYY-MM-DD.csv`
- `output/breakout_queries_YYYY-MM-DD.csv`
- `output/seed_comparison_YYYY-MM-DD.csv`
- `output/regional_opportunities_YYYY-MM-DD.csv`
- `output/scan_log.json`

## Interpretation

- **Breakout queries**: short-term opportunity spikes.
- **Seed comparison**: relative trend strength and stability.
- **Regional opportunities**: demand concentration by geography.
- **Patterns mode**: repeated weekly appearances indicate stronger bets.
