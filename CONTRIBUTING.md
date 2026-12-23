# Contributing

Thank you for helping improve this dataset. Corrections, additions and questions about the method are all welcome.

## Ground rules

- **Every value needs a public source.** Link the filing or document and say where the figure appears (page, footnote, table). SEC EDGAR filings are preferred. Values from paywalled or licensed sources cannot be added unless the fact is also public.
- **The published tables are rebuilt from source.** Version 2.0.0 is produced by `pipeline/run_all.py` from `inputs/`. Do not hand-edit published CSVs in `data/` or `database/investment_performance.duckdb`. Propose a source correction, a supplement row, or a verified override instead.
- **The performance end date is fixed.** Post-IPO market values are measured through 2 October 2026. A later price move is not a correction; rolling the end date forward is a maintainer decision made for a whole version.
- **Source rows are preserved.** Version 2.0.0 keeps source holder rows verbatim, including 46 firms and 49 positions classified as `individual_vehicle` (one founders row and named family trusts). Do not drop those rows. Users who want only institutional holders can filter `holder_type != 'individual_vehicle'`.
- **Keep the method separate from the data.** Proposals to change how a measure is defined go in a methodology issue first.

## How to propose a change

1. **Open an issue** using the [data correction](https://github.com/dan-g-odin/vc-value/issues/new?template=data_correction.yml), [missing entity](https://github.com/dan-g-odin/vc-value/issues/new?template=missing_entity.yml) or [methodology question](https://github.com/dan-g-odin/vc-value/issues/new?template=methodology_question.yml) form. Small, well-sourced corrections can go straight to a pull request.
2. **Edit the inputs, not the published tables.** Corrections belong in `inputs/` (supplement sources, `inputs/overrides_source.csv`, or reviewed skips). Keep identifiers stable: never renumber existing `company_id`, `listing_id`, `firm_id`, `fund_id`, `round_id`, `rel_id` or supplement `SUP#####` values.
3. **Record the evidence** in the row's source fields (`accession_number`, `evidence_url`, `exact_passage`, `holder_as_filed`, `note`).
4. **Rebuild and run the checks:**
   ```bash
   pip install -r requirements.txt
   python pipeline/run_all.py --out-dir /tmp/vc_value_rebuild
   python pipeline/test_database.py --out-dir /tmp/vc_value_rebuild
   python pipeline/test_database.py
   sha256sum -c SHA256SUMS.txt
   ```
   `pipeline/test_database.py` runs 437 checks against the packaged layout. After a rebuild, the generated CSVs should match `data/`. If a source correction changes published values, say so in the pull request.
5. **Schema changes** (new columns or tables) need an issue first. Update the pipeline, `docs/schema.sql`, `docs/dictionary.csv` and `datapackage.json`, then regenerate `SHA256SUMS.txt`.
6. **Add a line to `CHANGELOG.md`** under "Unreleased".

## Review

A maintainer checks the source, the rebuild and the effect on published tables, usually within a few weeks. Changes that move published values are batched into the next release, which gets a new version number. The all-versions Zenodo DOI remains [10.5281/zenodo.23455286](https://doi.org/10.5281/zenodo.23455286). A new version DOI is assigned by Zenodo when a GitHub release is published; it is not invented in the repository.

## Versioning

Releases follow semantic versioning adapted to data:
- **Major** (2.0.0): a change of method, scope, end date or schema that breaks comparability or existing code.
- **Minor** (2.1.0): corrections or additions that change values.
- **Patch** (2.0.1): documentation and metadata fixes that change no value.

Version 1.1.0 remains available from the `v1.1.0` Git tag and GitHub release.
