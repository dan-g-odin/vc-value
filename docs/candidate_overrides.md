# Candidate Overrides & Verification Queue (2026-12-21)

Read-only audit of date-ordering violations, blank position exit_refs, and Section 10 known traps. **Only primary-filing-verified overrides (3 rows in ops.overrides / overrides.csv) have been applied**; all remaining open items require primary-filing verification before entering ops.overrides.

## 1. Date-Ordering Violations (23 rows in conflicts.csv)

### High-Confidence Typo / Upstream Bug (Verify in Primary Filing First)
- **nio-inc::A4** (core.rounds): **VERIFIED & OVERRIDDEN** (0215-05-06 -> 2015-05-06) via NIO 424B4 (acc 0001193125-18-271849, Note F-29: 'In March and May 2015, the Company issued 130,000,000 shares of Series A-2 convertible redeemable preferred shares').
- **ixl-enterprises-inc::B** (core.rounds): **VERIFIED ACCURATE (NO OVERRIDE)** via iXL 424B1 (acc 0000940180-99-000630): 'the issuance of the CFN Series B Convertible Preferred Stock is expected to occur on the earlier of the closing of this offering or August 31, 1999'. Date is the concurrent/outside closing date in the prospectus.

### Incorporation Year vs. Operating Predecessor (Not Errors Where founded_basis = 'i')
- **genetron** (core.companies): founded_year = 2018 with founded_basis = 'i' (Cayman holding-company incorporation) vs first round 2015-07-17. Expected behavior; no override needed unless founding year is preferred.

### Remaining 20 founded_year > first_round_year Rows (Prospectus Check Needed)

| Company ID | founded_year | founded_basis | Earliest Round close_date | Source Export |
|---|---:|---|---|---|
| accentia-biopharmaceuticals | 2002 | f | 2001-08 | ipo |
| artistdirect-inc | 1999 | f | 1998-07 | ipo |
| atour-lifestyle-holdings-ltd | 2013 | f | 2012-12-23 | ipo |
| delcath-systems-inc | 1998 | f | 1988-08-22 | ipo |
| divine-interventures-inc | 1999 | f | 1998-05-15 | ipo |
| fatpipe-inc | 2009 | f | 2003-07-14 | ipo |
| horizon-pharma-inc | 2010 | f | 2005-10 | ipo |
| icx-technologies-inc | 2003 | f | 2002-12-31 | ipo |
| illuminet-holdings-inc | 1995 | f | 1989-08-15 | ipo |
| innocoll-ag | 2013 | f | 2007-12-05 | ipo |
| mavenir-systems | 2005 | f | 2004-07-20 | ipo |
| mortgage-com-inc | 1998 | f | 1996-12-24 | ipo |
| quantasing-group-ltd | 2019 | f | 2017-04 | ipo |
| septerna-inc | 2022 | f | 2021-11 | ipo |
| tubi | 2014 |  | 2012 | ma |
| ventyx-biosciences-inc | 2018 | f | 2016-12 | ipo |

## 2. Four Blank exit_ref Rows in core.positions

All 4 rows trace cleanly to companies marked status = 'S' (screened) in raw.vc__companies and present in raw.ma__screened (intentionally excluded from ma__deals):

| rel_id | firm_id | company_id | ma__screened deal_id | Acquirer | Screen Reason | Recommendation |
|---|---|---|---|---|---|---|
| R03197 | kaszek | restorando | 2019-restorando | TheFork (Tripadvisor) | us_vc_to_confirm | Leave unlinked unless promoted from ma__screened to ma__deals |
| R05322 | nea | drive-ai | 2019-drive-ai | Apple | asset_sale | Leave unlinked (screened asset sale, not a whole-company acquisition) |
| R05323 | northern-light | drive-ai | 2019-drive-ai | Apple | asset_sale | Leave unlinked (screened asset sale) |
| R05324 | ggv-capital | drive-ai | 2019-drive-ai | Apple | asset_sale | Leave unlinked (screened asset sale) |

## 3. Section 10 Known Traps Status (ipo v3.2, post v12.7, fr v1.79, vc v2.7)

| Company / Trap | Current Assembled Values | Status & Next Action |
|---|---|---|
| **RLX (RLX@2021)** | fr__company_totals = $0.005m (depth=F, 8 rounds sum $0.005m); ipo__profile = $72.0m; Section 10 note = $449m | **OPEN (High Priority):** fr__rounds appears to record nominal par value ($0.005m). Verify F-1 capitalization table before overriding. |
| **Oscar Health (OSCR@2021)** | fr__company_totals = $65.22m (depth=F) vs SUM(fr__rounds) = $1,000.22m vs ipo__profile = $1,600.0m | **OPEN (High Priority):** Upstream aggregation mismatch in fr__company_totals plus reverse-split (1-for-3) verification needed on early round prices. |
| **Vaxxinity (VAXX@2021)** | fr__company_totals = $338.85m (depth=F) vs ipo__profile = $27.0m (Section 10 note = $231m) | **OPEN:** >20% conflict logged in conflicts.csv; verify against S-1. |
| **Oddity (ODD@2023)** | fr__company_totals = $130.0m (depth=P) vs ipo__profile = $12.3m (Section 10 note = $45m) | **OPEN:** >20% conflict logged; complete fr round history from F-1. |
| **Klarna (KLAR@2025)** | Overridden: shares_out_m 717.855065 -> 377.255045; equity_value_usd_m 28714.203 -> 15090.202 | **VERIFIED & OVERRIDDEN** via Klarna 424B4 (acc 0002003292-25-000052): 377,255,045 economic ordinary shares; 340,600,020 Class B shares 'will have no dividend or other effective economic rights'. |
| **Metsera (MTSR@2025)** | fr = $648.3m vs ipo = $536.0m; conversion_ratio = 0.425582 | **VERIFIED IN 424B4** (acc 0001193125-25-018405): 'one-for-2.349723 reverse stock split... effected on January 27, 2025' (1/2.349723 = 0.425582, matches fr__series_terms). |
| **Lufax (LU@2020)** | Now in core.listings (ipo v3.2): offer = $13.50, equity_value = $32,914.97m, split_factor_f = 0.25000147, s = 0.018889 | **RESOLVED UPSTREAM:** Key matched in ipo v3.2 and Check 5 passes within 1%. |
