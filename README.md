# Product Radar

Hybrid product opportunity engine for US dropshipping research. **Milestone 1: data ingestion and scoring prototype.** This repository does not yet contain validated real-product recommendations.

## Repository layout

```text
product-radar/
├── src/product_radar/
│   ├── __init__.py        # Python package
│   ├── trends.py          # Google Trends RSS and Explore CSV connectors + SQLite history
│   ├── engine.py          # Experimental opportunity scoring
│   └── classifier.py      # RSS product relevance classification
├── scripts/
│   ├── trends.py          # CLI: import/fetch/report
│   ├── score_demo.py      # CLI: score synthetic examples
│   └── classify.py        # CLI: classify RSS terms and review candidates
├── data/
│   ├── samples/           # Synthetic product + observation datasets
│   ├── fixtures/          # Synthetic Google Trends RSS / CSV inputs
│   └── runtime/           # Generated local SQLite and JSON (gitignored)
├── tests/                 # unittest coverage
├── docs/
│   └── architecture.md
├── .github/workflows/     # CI checks
└── README.md
```

Requires **Python 3.10+**; no external Python packages needed for this prototype. Execute commands from the repository root.

## Quick start

```bash
python -m unittest discover -s tests -v
python scripts/trends.py import-rss data/fixtures/sample_trends_rss.xml
python scripts/trends.py import-explore data/fixtures/sample_explore.csv --keyword "drawer organizer"
python scripts/trends.py map-keyword --product-id P001 --keyword "drawer organizer"
python scripts/trends.py report
python scripts/classify.py classify
python scripts/classify.py candidates --label possible_product
python scripts/score_demo.py
```

## Real US trend collection

```bash
python scripts/trends.py fetch-rss
python scripts/trends.py report
```

The live RSS fetch requires internet access and has **not been verified end to end**. Alternatively export RSS from https://trends.google.com/trending and import it using `import-rss`.

To import historical search-interest for **one US keyword**, export a CSV from https://trends.google.com/trends/explore and run:

```bash
python scripts/trends.py import-explore your-export.csv --keyword "drawer organizer" --market US
```

**Data constraints:** Google Trends RSS approximate counts are lower bounds, not purchases. Explore values are normalized 0–100 within an export: do not directly compare independently normalized CSVs. The data under `data/samples` and `data/fixtures` is **synthetic** and only for demonstrations/tests; the opportunity weights and thresholds are unvalidated.

## Product relevance classification (next phase)

After importing or fetching RSS signals, classify them:

```bash
python scripts/classify.py classify
python scripts/classify.py candidates --label possible_product
python scripts/classify.py candidates --label product
python scripts/classify.py candidates --label uncertain
```

Use `--label all` to audit every label. The table records classifier version, detected tokens, a plain-language reason, confidence heuristic, and the original `signal_id` for each signal. This is **not an ML probability or a confirmed product**.

To manually correct a misclassification:

```bash
python scripts/classify.py review SIGNAL_ID --label possible_product --note "Verified physical product"
```

Manual overrides survive future rule-based reclassification. Data is retained in `data/runtime/radar.db`. The underlying RSS signals remain unchanged. Example: `bearista glass cold cup` is tentatively product-related, a football matchup is non-product, and the ambiguous term `memory` needs review. Famous brands and licensed fictional products are not assumed legal or suitable to resell.

The classifier intentionally favors conservative, explainable heuristics over recall. It is **not** yet connected to supplier validation or production opportunity scoring.

## Development

All runtime outputs go under `data/runtime/` and are ignored by Git. CI runs the unit test suite. See [architecture notes](docs/architecture.md) for module boundaries and next steps.
