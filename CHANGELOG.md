# Changelog

All notable changes to the dataset are recorded here. Major versions indicate a change of method, scope, end date, or schema that breaks comparability or existing code.

## [2.0.0] - 2026-12-23

**Major rebuild replacing the v1.1.0 file structure and schema.** This release rebuilds `vc-value` from the ground up into a comprehensive, auditable five-export investment-performance database with deterministic rebuild scripts, full provenance, and a 437-check validation suite. Version 1.1.0 remains available via the `v1.1.0` Git tag and GitHub release for users who need the earlier schema or tables.

### Scope & Architecture Changes
- **Unified five-export relational database** combining Funding Rounds (`fr` v1.79, as of 2026-12-11), IPOs (`ipo` v3.2, as of 2026-12-11; with prior `ipo` v2.5 retained verbatim in `raw`), M&A (`ma` v4.49, as of 2026-12-16), Post-IPO Performance (`post` v12.7, built 2026-12-10, data date 2026-10-02), and VC Firm Portfolios (`vc` v2.7, as of 2026-12-11), plus `vc-value` v1.1.0 reference supplements and primary-filing SEC EDGAR holder supplements.
- **Broadened company scope:** Covers venture-backed, growth-equity-backed, and corporate-backed companies across all sectors (including life sciences). Growth-equity and corporate-backed companies are explicitly retained in scope.
- **Tier-1 zero-holder gap research completed (Batches 1–201):** Added **8,858** primary-filing supplement positions (`SUP00001`–`SUP08858`) and **2,396** supplement firms from SEC EDGAR IPO/direct-listing prospectuses, resolving **2,196** exits ($1,322.267bn resolved exit equity; $574.842bn pipeline-computed holdings). All 1,809 remaining Tier-1 zero-holder gaps have been reviewed and logged in `inputs/gaps_reviewed_skipped.csv`.
- **Reproducible pipeline & DuckDB artifact:** Added `pipeline/` scripts (with repo-relative paths), `inputs/` raw exports and research files, `database/investment_performance.duckdb` (~60 MB), `datapackage.json`, `docs/schema.sql`, `docs/dictionary.csv`, and `pipeline/test_database.py` (437/437 checks passing).

### Verified Row Counts (v2.0.0, build 2026-12-21)
- **Core tables:** `companies.csv` (5,519), `rounds.csv` (12,445), `round_investors.csv` (26,638), `listings.csv` (4,488), `post_ipo.csv` (4,968), `deals.csv` (1,017), `firms.csv` (4,331), `funds.csv` (1,912), `positions.csv` (14,995).
- **Analytical views:** `company_panel.csv` (5,519), `position_panel.csv` (14,995), `benchmark_series.csv` (568).
- **Operations & audit tables:** `conflicts.csv` (953), `gaps.csv` (29,303), `orphans.csv` (246), `overrides.csv` (11 active verified overrides), `audit_sample.csv` (75).
- **Supplement tables:** `supplements_positions.csv` (8,858), `supplements_firms.csv` (2,396), `supplements_funds.csv` (6,144), `supplements_benchmarks.csv` (158).

### Disclosures & Known Issues
- **Individual-vehicle & natural-person holdings:** Unlike v1.1.0, which omitted natural-person holder lines, v2.0.0 preserves source rows verbatim. `core.firms` contains 46 firms (49 positions) with `holder_type = 'individual_vehicle'`, including 1 explicit natural-person founders row (`fam:founders-bhavin-shah-306-163-and-vaibhav-nivargi`, `R02509` in Moveworks), 14 named trusts (16 positions), 1 family limited partnership, and 30 personal/founder holding companies (31 positions). See `docs/LIMITATIONS_AND_KNOWN_ISSUES.md` for the full inventory.
- **Disclosed judgment calls & lower-tier gaps:** Documented in `docs/LIMITATIONS_AND_KNOWN_ISSUES.md` without rewriting source records.

---

## [1.1.0] - 2026-10-26

- **Data correction, Initialized Capital fund split (changes values and ranks, so the next release is a minor version).** In 1.0.0 the holder-name rule credited all of Initialized's Coinbase shares to Initialized II, L.P. The Coinbase investors' rights agreement (S-1/A Ex4.2, 15 March 2021) names three Initialized vehicles: Initialized Capital Special Opportunities Fund I, L.P. among the earliest investors, and Initialized II, L.P. and Initialized Annex L.P. next to the 2018 Series E investors. The book's note abbreviated the first as "SOF I", so the rule matched only "Initialized II".
  - **Special Opportunities Fund I is Initialized's debut fund** (generation `initialized-capital--initialized-i`): the only 2012-era Initialized entity on EDGAR (Form D 0001542689-12-000001), and listed in Initialized Capital Management's Form ADV of 27 March 2026. Its display name in `fund_metrics.csv` is now the full legal name.
  - **Coinbase (`COIN`):** the $300k seed went in during 2012 and January 2013, before Initialized II's first sale on 24 May 2013 (Form D/A 0001577804-13-000002), and is about 0.66 points of the 0.8% stake. The seed share, 82.5%, now goes to Fund I (`A01143`); the Series C and E follow-ons, 17.5%, are split equally between Initialized II (`A00642`) and the Annex, which belongs to the Initialized III generation (`A01144`). No filing gives per-fund share counts; the fund ranges use 55%–91% for Fund I.
  - **Instacart (`CART`):** moved from Initialized III to Fund I (`A00641`). No filing names Initialized; the book records a 2012 seed cheque, when only Fund I existed, but the entry year was not in `entry_year`, so the no-entry rule had used the listing year less six.
  - **Weave (`WEAV`):** basis corrected to the holder name (the IRA names Initialized Capital II, L.P.); same fund, no value change.
  - **Blend (`BLND`):** holding added as known but unsized (`H2313`, allocation `A01145` to Initialized II, named in Blend's IRA of 11 January 2021). No value, so no figure changes.
  - **Effect:** Initialized Capital Special Opportunities Fund I moves from 118th to **8th** of 408 funds (34.3x consistency-adjusted, 59.3x plain; range 14.0x–57.5x). Initialized II moves from 76th to 245th and Initialized III from 377th to 366th; 206 other funds move by one place. Firm figures and the firm ranking are unchanged (Initialized stays 103rd), as is the stage-weighted companion ranking. Report version 8 (§4) still shows the old fund figures.
  - **Files:** `holdings.csv` (+1 row), `fund_allocations.csv` (3 rows changed, 3 added), `listings.csv` (`BLND` holder lines), `firms.csv` (Initialized `n_listings`), `holding_stage_weights.csv` (+1 row), `fund_metrics.csv` (Initialized rows and fund ranks).
- **Documentation:** Zenodo DOI added to the README (badge and citation), CITATION.cff and datapackage.json (all versions: 10.5281/zenodo.23455286; version 1.0.0: 10.5281/zenodo.23455287). Issue links in the README and CONTRIBUTING.md open the issue forms; the README links to Discussions; one limitations bullet reworded; the release procedure covers browser uploads of hidden files and Zenodo set-up. No data changed.

## [1.0.0] - 2026-10-18

First public release.

- **Data:** 424 listings, 792 firms and other institutional holders, 1,955 holder lines, 3,422 fund vehicles in 1,789 fund generations, 1,142 fund allocations, and benchmark prices; derived firm and fund metrics, robustness checks, company summaries and the companion stage-weighted ranking; reference tables for the method.
- **Basis:** holdings book v17 and fund files v17, the inputs to analysis report version 8 (18 October 2026). Performance end date: the close on 2 October 2026.
- **Left out of the public release:** 358 holder lines of natural persons (founders, executives and individual investors). They enter no figure.
- **Formats:** CSV tables with Frictionless Table Schemas and a Data Package descriptor; a consolidated SQLite database.
- **Tooling:** validation with recomputation of the headline figures, SQLite build, data-dictionary generation, release-metadata script, continuous integration, examples.
- **Known issues:** see [docs/limitations.md](docs/limitations.md#known-data-issues-in-version-100).

## History before the public release

The data were built in eight internal report versions between 4 and 18 October 2026: the holdings book grew from a census of prospectus holder tables (book v2) through accuracy audits, SPAC mergers and omitted listings (v13–v15), a coverage check of investor agreements and 13F filings (v16) and fund-level attribution (v17). The fund histories were built from Form D filings, fund announcements and public reports. Appendix D of the [analysis report](docs/report/value_per_dollar_report_v8.md) lists every change since report version 5.
