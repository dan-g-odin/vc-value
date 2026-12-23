# Methodology & Audit Guide (v2.0.0)

## 1. Architecture

The database is organised into four DuckDB schemas (exported to CSV in `data/` and defined in `docs/schema.sql` and `docs/dictionary.csv`):

1. **`raw`** — Untouched verbatim loads of all source CSVs from the five masterfile exports (`fr`, `ipo`, `ma`, `post`, `vc`), plus the prior `ipo` v2.5 export retained for version-diff auditing, and the three `vc-value` v1.1.0 reference CSVs (`fund_generations.csv`, `fund_vehicles.csv`, `benchmark_prices.csv`). Hand-off outbox files (`*_outbox_*.csv`) are intentionally skipped as data and logged in `docs/build_log.md`.
2. **`core`** — Nine normalised entity tables (`companies`, `rounds`, `round_investors`, `listings`, `post_ipo`, `deals`, `firms`, `funds`, `positions`) preserving 100% of source rows without silent drops or silent imputation.
3. **`views`** — Analytical panels (`company_panel`, `position_panel`, `benchmark_series`) joining core entities with deterministic value and return calculations.
4. **`ops`** — Audit, provenance, and research tables (`conflicts`, `gaps`, `orphans`, `overrides`, `supplements_benchmarks`, `supplements_funds`, `supplements_firms`, `supplements_positions`, `build_log`).

## 2. Scope

- **Company backing:** Venture-backed (`V`), growth-equity-backed (`G`), and corporate-backed (`C`) companies are all kept in scope.
- **Sectors:** All sectors, including life sciences / healthcare, are included.
- **Performance end date:** Post-IPO market performance (`post` v12.7) is measured through **2 October 2026**.

## 3. Primary-Filing Supplements (Tier-1 Gap Research)

To fill zero-holder gaps in `core.listings` (Tier-1 gaps), SEC EDGAR IPO and direct-listing prospectuses (final 424B4 / priced S-1/F-1 amendments not marked "subject to completion") were systematically researched across Batches 1–201:

- **Inputs:** `inputs/supplements_firms_source.csv` (2,396 firms) and `inputs/supplements_positions_source.csv` (8,858 positions, `SUP00001`–`SUP08858`).
- **Provenance:** Every supplemented position carries `src_export = 'supplement_edgar'`, SEC filing accession number, filing form/date, share counts, pre- and post-offering stakes, and holder-as-filed text.
- **Exclusions & skips:** Remaining Tier-1 zero-holder listings with no qualifying final IPO/direct-listing prospectus on EDGAR (1,809 listings) are logged with reasons in `inputs/gaps_reviewed_skipped.csv`.
- **No silent overwrites:** Supplement rows append alongside VC-export rows; no populated VC-export cell is overwritten.

## 4. Verified Overrides

Eleven verified source-data errors are corrected deterministically in `pipeline/08c_apply_overrides.py` from `inputs/overrides_source.csv` and logged in `data/overrides.csv` (while leaving `raw` tables completely untouched):

- 1 date typo (`nio-inc::A4` close date `0215-05-06` → `2015-05-06`)
- 2 Klarna (`KLAR@2025`) share count & equity value corrections (`shares_out_m` and `equity_value_usd_m`)
- 4 private-capital / round-amount corrections (`rlx-technology-inc`, `vaxxinity-inc`, `metsera-inc::B`, `metsera-inc`)
- 4 founded-year corrections (`carbonite-inc`, `china-finance-online-co-ltd`, `nextcard-inc`, `star-media-network-inc`)

## 5. Automated Checks & Reproducibility

Running `pipeline/run_all.py` executes Checks 1–11 (`pipeline/09_checks.py`), including a full clean-room second rebuild (Check 11) that verifies SHA-256 byte identity across all 22 generated CSV files. `pipeline/test_database.py` runs 437 standalone assertions covering `datapackage.json` byte/hash/schema parity, `schema.sql` parity, primary-key uniqueness, referential integrity, offer-price parity, return cross-checks, combined-stake bounds, override propagation, and source fidelity.
