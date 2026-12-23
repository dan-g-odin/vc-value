# Investment Performance Database (`vc-value` v2.0.0)

An open, auditable relational database of private-backed companies, funding rounds, IPOs, M&A exits, post-IPO public-market performance, and institutional investor holdings.

Version **2.0.0** (released **2026-12-23**, underlying data build **2026-12-21**) is a ground-up rebuild of `dan-g-odin/vc-value` replacing the v1.1.0 file layout and schema. Version 1.1.0 remains accessible via the `v1.1.0` Git tag and GitHub release.

## Scope

- **Company backing:** Venture-backed (`V`), growth-equity-backed (`G`), and corporate-backed (`C`) companies across all sectors, including life sciences. Growth-equity and corporate-backed companies are explicitly kept in scope.
- **Coverage:** 5,519 companies, 4,488 public listings (IPOs, direct listings, SPAC mergers, other mergers), 4,968 post-IPO performance horizon observations (data date **2026-10-02**), 1,017 M&A deals, 12,445 private funding rounds, 26,638 round-investor links, 4,331 investor firms, 1,912 funds, and 14,995 investor positions (6,137 from the VC portfolio export + 8,858 primary-filing supplement positions from SEC EDGAR prospectuses).
- **Tier-1 gap research:** Completed through Batch 201 (all 1,809 remaining Tier-1 zero-holder gaps reviewed and skipped in `inputs/gaps_reviewed_skipped.csv`). Lower-priority gaps (Tiers 2–5) remain logged in `data/gaps.csv`.

## Source Export Versions

| Prefix | Source Export | Version | Build Date | As-Of / Data Date |
|---|---|---:|---|---|
| `fr` | Funding Rounds Data Masterfile | 1.79 | 2026-12-11 | 2026-12-11 |
| `ipo` | IPO Data Masterfile | 3.2 | 2026-12-11 | 2026-12-11 |
| `ma` | MA-Data-Masterfile | 4.49 | 2026-12-16 | 2026-12-16 |
| `post` | Post-IPO-Performance-Data-Masterfile | 12.7 | 2026-12-10 | 2026-10-02 |
| `vc` | VC Firm Portfolio | 2.7 | 2026-12-11 | 2026-12-11 |
| `sup_vcv` | `vc-value` Reference Supplements | v1.1.0 | 2026-10-26 | 2026-10-02 |
| `supplement_edgar` | Primary-Filing SEC EDGAR Holder Supplements | Batch 201 | 2026-12-23 | 2026-12-23 |

*(Prior export `ipo` v2.5 is also preserved untouched in `inputs/raw_exports/` and loaded into `raw` for automated version-diff auditing.)*

## Repository Layout

```text
.
├── data/                     # Published CSV tables (20 datapackage CSVs + audit_sample.csv)
├── database/
│   └── investment_performance.duckdb   # Complete DuckDB database (~60 MB; also suitable as a GitHub release asset)
├── pipeline/                 # Deterministic rebuild scripts (01..09, run_all.py) and test suite (test_database.py)
├── inputs/                   # Untouched raw export zips, v1.1.0 reference CSVs, supplement sources, overrides, skips
├── docs/                     # dictionary.csv, schema.sql, build_log.md, release_log.md, METHODOLOGY.md, LIMITATIONS_AND_KNOWN_ISSUES.md
├── datapackage.json          # Frictionless Tabular Data Package metadata (v2.0.0)
├── SHA256SUMS.txt            # SHA-256 checksums for published files
├── CITATION.cff              # Citation metadata (v2.0.0)
├── CHANGELOG.md              # Release history
├── LICENSE                   # Creative Commons Attribution 4.0 International (CC BY 4.0)
├── requirements.txt          # Python dependencies (duckdb)
└── README.md
```

## Primary Keys & Core Tables

| Table (`data/*.csv`) | DuckDB Table | Primary Key | Rows |
|---|---|---|---:|
| `companies.csv` | `core.companies` | `company_id` | 5,519 |
| `rounds.csv` | `core.rounds` | `round_id` | 12,445 |
| `round_investors.csv` | `core.round_investors` | `round_investor_id` | 26,638 |
| `listings.csv` | `core.listings` | `listing_id` | 4,488 |
| `post_ipo.csv` | `core.post_ipo` | `(listing_id, horizon_code)` | 4,968 |
| `deals.csv` | `core.deals` | `deal_id` | 1,017 |
| `firms.csv` | `core.firms` | `firm_id` | 4,331 |
| `funds.csv` | `core.funds` | `fund_id` | 1,912 |
| `positions.csv` | `core.positions` | `rel_id` | 14,995 |
| `company_panel.csv` | `views.company_panel` | `company_id` | 5,519 |
| `position_panel.csv` | `views.position_panel` | `rel_id` | 14,995 |
| `benchmark_series.csv` | `views.benchmark_series` | `(benchmark_code, date)` | 568 |

Operational and supplement tables in `data/`: `conflicts.csv` (953), `gaps.csv` (29,303), `orphans.csv` (246), `overrides.csv` (11), `audit_sample.csv` (75), `supplements_benchmarks.csv` (158), `supplements_funds.csv` (6,144), `supplements_firms.csv` (2,396), `supplements_positions.csv` (8,858).

Full column definitions live in `docs/dictionary.csv` and PostgreSQL-portable DDL in `docs/schema.sql`.

## Quick Start: Querying with DuckDB

```bash
pip install -r requirements.txt
python -c "
import duckdb
con = duckdb.connect('database/investment_performance.duckdb', read_only=True)
print(con.execute('''
    SELECT listing_backing, COUNT(*) AS companies,
           ROUND(SUM(primary_exit_value_usd_m)/1000.0, 2) AS exit_value_usd_bn
    FROM views.company_panel
    GROUP BY listing_backing
    ORDER BY companies DESC
''').fetchall())
"
```

Or query any CSV directly without DuckDB:

```python
import csv
with open("data/company_panel.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
print(len(rows))
```

## Rebuilding & Verifying from Source Inputs

Every published CSV and the DuckDB file can be deterministically rebuilt from `inputs/` using `pipeline/run_all.py`:

```bash
pip install -r requirements.txt

# 1. Validate the packaged release as shipped (437 automated checks)
python pipeline/test_database.py

# 2. Rebuild from scratch into a separate directory and verify
python pipeline/run_all.py --out-dir /tmp/vc_value_rebuild
python pipeline/test_database.py --out-dir /tmp/vc_value_rebuild
```

All paths in `pipeline/` are relative to the repository root. Note that `docs/build_log.md` and `docs/release_log.md` are preserved byte-identical from the original build environment (which ran under `/workspace/investment_db/`); see `docs/LIMITATIONS_AND_KNOWN_ISSUES.md` for the exact path mapping.

## Limitations, Disclosures & Methodology

- **Methodology:** See `docs/METHODOLOGY.md` for how the five exports, v1.1.0 reference supplements, SEC EDGAR holder supplements, and 11 verified overrides are combined.
- **Known issues & disclosures:** See `docs/LIMITATIONS_AND_KNOWN_ISSUES.md` for standing caveats, disclosed medium-confidence judgment calls left unchanged, and the full inventory of the 46 `individual_vehicle` firms (49 positions), including natural-person and family-trust rows.

## Licence & Citation

This dataset is released under the **Creative Commons Attribution 4.0 International (CC BY 4.0)** licence (see `LICENSE`).

If you use this dataset, please cite it using `CITATION.cff`:

> Gray, D. (2026). *Investment Performance Database (vc-value): Private rounds, IPOs, M&A, post-IPO performance, and institutional holdings* (Version 2.0.0) [Dataset]. Odin. All-versions DOI: https://doi.org/10.5281/zenodo.23455286. Repository: https://github.com/dan-g-odin/vc-value.
