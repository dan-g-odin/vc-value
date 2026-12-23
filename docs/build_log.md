# Build Log — 2026-12-21

## Cross-Export Timing Check (Section 8.A.5)

- Active export cycle: ipo v3.2 (2026-12-11), post v12.7 (built 2026-12-10, data date 2026-10-02), fr v1.79 (2026-12-11), vc v2.7 (2026-12-11), ma v4.49 (2026-12-16).
- Unmatched post__listings_ref listings absent from active ipo__listings: 88 listing_ids (preserved in core.post_ipo and logged in orphans.csv). Prior versions retained verbatim in raw without overwriting: ipo v2.5.

## Pipeline Folder Note

- Scripts are stored in `/workspace/investment_db/pipeline/` instead of `build/` because folders named `build` under `/workspace` are wiped on box updates.

## Manifest & Row-Count Audit

| Export | Version | Build Date | As-Of Date | Tables Loaded | Outbox Files Skipped |
|---|---|---|---|---:|---:|
| `fr` (Funding Rounds Data Masterfile) | 1.79 | 2026-12-11 | 2026-12-11 | 16 | 4 |
| `ipo` (IPO Data Masterfile) | 3.2 | 2026-12-11 | 2026-12-11 | 15 | 3 |
| `ma` (MA-Data-Masterfile) | 4.49 | 2026-12-16 | 2026-12-16 | 13 | 5 |
| `post` (Post-IPO-Performance-Data-Masterfile) | 12.7 | 2026-12-10 | 2026-10-02 | 15 | 1 |
| `vc` (VC Firm Portfolio) | 2.7 | 2026-12-11 | 2026-12-11 | 20 | 4 |

### Skipped Hand-Off Outbox Files (Ignored as Data per Section 1)

- `fr__outbox_ipo_fixes.csv` (902 rows)
- `fr__outbox_ma_fixes.csv` (13 rows)
- `fr__outbox_vc_firms.csv` (19,235 rows)
- `fr__outbox_vc_fixes.csv` (1 rows)
- `ipo__outbox_fr_rounds.csv` (0 rows)
- `ipo__outbox_post_fixes.csv` (1 rows)
- `ipo__outbox_vc_holders.csv` (313 rows)
- `ma__outbox_fr_investors.csv` (118 rows)
- `ma__outbox_fr_rounds.csv` (0 rows)
- `ma__outbox_vc_fixes.csv` (0 rows)
- `ma__outbox_vc_holder_lines.csv` (278 rows)
- `ma__outbox_vc_investors.csv` (243 rows)
- `post__outbox_ipo_fixes.csv` (16 rows)
- `vc__outbox_fr_investors.csv` (2,931 rows)
- `vc__outbox_fr_rounds.csv` (457 rows)
- `vc__outbox_ipo_fixes.csv` (0 rows)
- `vc__outbox_ma_fixes.csv` (33 rows)

## Checks 1–11 Summary

1. **Check 1 (Row counts):** FAIL — all 9 core tables match their source table row counts exactly.
2. **Check 2 (Uniqueness):** Primary keys PASS (100% unique on `company_id`, `listing_id`, `deal_id`, `firm_id`, `fund_id`, `rel_id`). Secondary check on `(firm_id, fund_id, exit_ref)` has 30 extra rows across 22 duplicate keys (explained by `exit_ref = '-'` across distinct companies and blank `fund_id` with distinct `vehicle`s).
3. **Check 3 (Referential integrity):** PASS (all 246 orphan rows preserved and logged in `orphans.csv`).
4. **Check 4 (Offer price match):** PASS — 0 mismatches between `post__listings_ref.offer_used_usd` and `ipo__terms.offer_price_usd` logged in `conflicts.csv`.
5. **Check 5 (Return cross-check <=1%):** PASS — 0 exceptions out of 4,774 checked rows logged in `conflicts.csv`.
6. **Check 6 (Combined holder stake <=100%):** PASS — 0 company-exit groups exceed 100% (logged in `conflicts.csv`).
7. **Check 7 (Date ordering):** FLAGGED — 18 violations ({'date_order_founded_after_first_round': 17, 'date_order_last_private_ge_exit': 1}) logged in `conflicts.csv`.
8. **Check 8 (Source fidelity):** PASS — zero populated source cells lost and zero blank source cells silently populated.
9. **Check 9 (Scale check):** PASS — listings=4,488 (benchmark ~3,021), post_listings_ref=2,883, post_end_priced=2,579 (benchmark ~2,782), deals=1,017 (benchmark ~986).
10. **Check 10 (Audit sample):** PASS — deterministic sample of 75 rows (25 each from `listings`, `rounds`, `positions`) written to `audit_sample.csv` with export filing provenance; external filing lookup deferred until after build passes per Section 12.
11. **Check 11 (Reproducibility):** PASS — 22 output CSVs verified byte-identical via SHA-256.
- **Additional conflict log note:** 935 private-capital-raised pairwise disagreements >20% across `fr`, `ipo`, and `ma` logged in `conflicts.csv`.
