# Product Radar architecture (Milestone 1)

## Boundaries
- `src/product_radar/trends.py`: external Google Trends ingestion, parser, normalized `trend_signals` history, provenance, deduplication, keyword mapping.
- `src/product_radar/engine.py`: separate synthetic-demo opportunity scoring. **Not yet wired to real signals.**
- `scripts/`: thin executables that import package modules; keep business logic in `src/`.
- `data/samples/` and `data/fixtures/`: synthetic static demonstration inputs.
- `data/runtime/`: local SQLite database and JSON reports; excluded from Git.
- `tests/`: standard-library unit tests. CI checks every PR.

## Data flow
Google Trends RSS / Explore CSV → parse & validate → SQLite `trend_signals` → research keyword mapping.
Separately: demo products & weekly observations → rules-based scoring → local ranked JSON + SQLite `runs`.

## Next milestones
1. Verify live US RSS feed collection and schema against source.
2. Assemble category-scoped product keyword watchlists.
3. Add measured historical observations and source comparability rules.
4. Correlate marketplace and supplier evidence before ranking actual opportunities.
5. Move to a server database and dashboard only when required.

Risks: Trends feed often includes non-products; relative Explore indices are not independently comparable; social and CAC sample inputs are invented, not measured.
