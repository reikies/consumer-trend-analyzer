# Consumer Trend Analyzer

Free-first niche keyword research system with a weekly workflow and a Streamlit dashboard.

## Why This Exists

This project follows a professional sequence:

1. Collect demand signals.
2. Validate trend quality and repeatability.
3. Pick channel after niche validation.

## Quickstart

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Run a scan:

```bash
python keyword_scanner.py --seeds "how to fix,best tool for,alternative to"
```

3. Build weekly snapshot metrics:

```bash
python scripts/build_weekly_snapshot.py
```

4. Launch the dashboard:

```bash
streamlit run app.py
```

## Core Commands

```bash
python keyword_scanner.py
python keyword_scanner.py --seeds "kw1,kw2,kw3"
python keyword_scanner.py --category health
python keyword_scanner.py --patterns
python scripts/run_scan.py --seeds "kw1,kw2" --category technology
python scripts/build_weekly_snapshot.py
```

## Documentation

- [Pro workflow](docs/pro-keyword-research-workflow.md)
- [Data sources for v1](docs/data-sources-v1.md)
- [Weekly operations](docs/weekly-operations.md)
- [Scanner runbook](docs/keyword-scanner-runbook.md)

## Project Layout

- `keyword_scanner.py`: Google Trends scan and CSV output generation.
- `scripts/run_scan.py`: Scanner runner + ingestion into SQLite.
- `scripts/build_weekly_snapshot.py`: Pattern detection and opportunity scoring.
- `app.py`: Streamlit dashboard.
- `src/data/repository.py`: Storage and ingestion layer.
- `src/scoring/opportunity_score.py`: Opportunity scoring logic.
- `data/keyword_research.db`: SQLite database (created automatically).
- `output/`: CSV outputs from scans and snapshots.
