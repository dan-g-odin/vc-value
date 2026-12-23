## What changes

<!-- Which tables, inputs or pipeline steps change, and why. Link the issue it resolves. -->

## Sources

<!-- Public sources for every changed value (filing links, with page or footnote). -->

## Checklist

- [ ] Every changed value cites a public source in the row's source/note fields.
- [ ] Published CSVs and the DuckDB file were regenerated with `python pipeline/run_all.py` (or the maintainers were asked to rebuild them).
- [ ] `python pipeline/test_database.py` reports 437 passed.
- [ ] `sha256sum -c SHA256SUMS.txt` succeeds after any published-file change.
- [ ] `CHANGELOG.md` has an entry under "Unreleased".
- [ ] `individual_vehicle` rows were not dropped.
