# Product Radar — Hybrid Product Opportunity Engine

An early-stage, US-focused dropshipping product research prototype. Discover Google search trends, retain raw evidence, and experiment with product opportunity scoring.

## Current status

- Google Trends Trending Now US RSS importer (network access required for live fetch)
- Google Trends Explore single-keyword historical CSV importer
- SQLite source-level history, stable deduplication, import provenance
- Research keyword/product mapping and basic report
- Separate scoring engine using **synthetic demo observations** only
- No live product opportunity rankings or supplier validation yet

Python 3.10+; no third-party packages required.

## Quickstart

```bash
python -m unittest discover -s tests -v
python trends.py import-rss examples/sample_trends_rss.xml
python trends.py import-explore examples/sample_explore.csv --keyword "drawer organizer"
python trends.py map-keyword --product-id P001 --keyword "drawer organizer"
python trends.py report
python engine.py
```

**Sample CSV/XML inputs are synthetic** and exist only to test the pipeline. Running `engine.py` ranks fictional product observations, not real current trends.

## Real US Trends collection

```bash
python trends.py fetch-rss
python trends.py report
```

If network fetch is blocked, use the RSS export from https://trends.google.com/trending and import with `python trends.py import-rss your-feed.xml`.

Historical series: use https://trends.google.com/trends/explore, select **United States**, **one keyword**, a historical date window, and export CSV:

```bash
python trends.py import-explore multiTimeline.csv --keyword "drawer organizer" --market US
```

**Interpretation:** RSS reported searches are approximate lower bounds, not sales. Explore index values are 0–100 relative to a specific export context and are **not directly comparable across independently normalized exports**. Do not combine these with generic social counts as if they shared a scale.

## Architecture

- `trends.py` — source ingestion, normalization, durable `trend_signals` table
- `engine.py` — isolated, rules-based prototype scoring on sample data
- `products.csv`, `observations.csv` — **demo inputs, not verified marketplace evidence**
- `examples/` — artificial input fixtures
- `tests/` — ingestion and scoring tests
- `radar.db`, `ranked_products.json` — locally generated and ignored by Git

## Next steps

1. Verify live fetch behavior against the current Google Trends RSS format.
2. Create an approved, maintained product keyword watchlist.
3. Track at least 8–12 weeks of like-for-like observations per keyword.
4. Build product relevance and data coverage checks before joining real signals to scoring.
5. Add marketplace demand and supplier-price evidence, then backtest recommendations.

The 75+ shortlist threshold and scoring weights are **hypotheses**, not validated purchasing recommendations.
