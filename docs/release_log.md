# Release Log — 2026-12-21 (Initial Baseline Release)

## What Changed Since Last Release

- Active export versions: fr v1.79, ipo v3.2, ma v4.49, post v12.7, vc v2.7.
- Core tables assembled: 5,519 companies, 4,488 listings, 4,968 post-IPO horizon rows, 1,017 M&A deals, 12,445 private rounds, 26,638 round-investor rows, 4,331 firms, 1,912 funds, 14,995 positions.
- Logged 953 conflicts, 246 orphan rows, and 29,303 gap queue items. Zero overrides or external supplements applied in this baseline build.


## Export Upgrade Diff: ipo v2.5 (2026-11-11) -> v3.2 (2026-12-11)

| Table | Old Rows | New Rows | Added | Removed | Changed Rows | Material Overwrites | Unexplained | Added Columns |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| ipo__coverage | 4 | 4 | 0 | 0 | 0 | 0 | 0 | revenue, cusip |
| ipo__derived_listing | 4,472 | 4,488 | 16 | 0 | 513 | 0 | 0 | hq_region |
| ipo__dict | 149 | 151 | 2 | 0 | 0 | 0 | 0 |  |
| ipo__financials | 248 | 248 | 0 | 0 | 0 | 0 | 0 |  |
| ipo__id_changes | 3 | 10 | 7 | 0 | 0 | 0 | 0 |  |
| ipo__listings | 4,472 | 4,488 | 16 | 0 | 2,226 | 3 | 0 |  |
| ipo__open_work | 15 | 15 | 0 | 0 | 0 | 0 | 0 |  |
| ipo__profile | 2,898 | 4,488 | 1,590 | 0 | 2,804 | 1 | 0 |  |
| ipo__prov | 5,636 | 9,423 | 3,787 | 0 | 0 | 0 | 0 |  |
| ipo__screened | 441 | 632 | 191 | 0 | 0 | 0 | 0 |  |
| ipo__sources | 45 | 48 | 3 | 0 | 0 | 0 | 0 |  |
| ipo__spac_terms | 101 | 103 | 2 | 0 | 1 | 0 | 0 |  |
| ipo__sweeps | 11 | 21 | 10 | 0 | 0 | 0 | 0 |  |
| ipo__tables | 16 | 16 | 0 | 0 | 0 | 0 | 0 |  |
| ipo__terms | 2,826 | 2,842 | 16 | 0 | 322 | 1 | 0 |  |

### Material Non-Blank Value Overwrites & Stated Reasons

- ipo__listings BKSY@2021.company_id: osprey-tech-acq-corp -> blacksky-technology (explained=True; ipo__id_changes(->blacksky-technology): the key was the SPAC's; asked by the Post-IPO export v12.7 (outbox_ipo_fixes))
- ipo__listings IVII@2003.listing_date: 2003-07-16 -> 2003-07-17 (explained=True; ipo__prov(c): first trade per the Q2 2003 10-Q (Post-IPO export v12.7))
- ipo__listings ONXS@1999.listing_date: 1999-02-11 -> 1999-02-12 (explained=True; ipo__prov(c): first trade per the FY2000 10-K (Post-IPO export v12.7))
- ipo__profile ENRD@2026.hq_country: US -> SE (explained=True; ipo__prov(c): SEC record of the SPAC's CIK; replaced by the listed company's record (no country code in the record))
- ipo__terms BBTX@2026.exchange: Nasdaq -> NasdaqGS (explained=True; ipo__prov(c): tier from the 424B4 cover)

## Gap Summary by Priority Tier

| Tier | Gap Category | Items | Sum Exit Value at Stake ($m) |
|---:|---|---:|---:|
| 1 | `no_holders` | 1,542 | 43,435.7 |
| 1 | `no_holders_life_sciences` | 267 | 62,861.8 |
| 2 | `position_no_fund` | 12,876 | 34,660,659.7 |
| 2 | `position_no_entry` | 10,837 | 26,124,407.2 |
| 3 | `incomplete_rounds` | 3,285 | 1,496,444.5 |
| 3 | `incomplete_rounds_capital_conflict_gt20pct` | 273 | 299,773.7 |
| 4 | `ma_modelled_position_value` | 51 | 65,016.8 |
| 4 | `ma_below_100m` | 17 | 848.6 |
| 5 | `failure_no_end_price` | 155 | 77,142.9 |

## Top 50 Priority-Queue Items for Next Research Cycle (Ranked by Tier & Exit Value at Stake)

| Rank | Tier | Category | Key | Company | Sector | Exit Value ($m) | Detail |
|---:|---:|---|---|---|---|---:|---|
| 1 | 1 | `no_holders` | `AR@2013` | Antero Resources | IND | 11,444.4 | primary_exit_type=listing; n_positions=0 |
| 2 | 1 | `no_holders_life_sciences` | `2026-kelonia-therapeutics` | Kelonia Therapeutics | LS | 7,000.0 | primary_exit_type=deal; n_positions=0 |
| 3 | 1 | `no_holders_life_sciences` | `2015-acerta-pharma` | Acerta Pharma | LS | 4,000.0 | primary_exit_type=deal; n_positions=0 |
| 4 | 1 | `no_holders` | `ENHA@2026` | Enhanced Group Inc. | OTH | 3,810.7 | primary_exit_type=listing; n_positions=0 |
| 5 | 1 | `no_holders_life_sciences` | `2025-halda-therapeutics` | Halda Therapeutics | LS | 3,050.0 | primary_exit_type=deal; n_positions=0 |
| 6 | 1 | `no_holders` | `NWCL@2026` | Newcleo Ltd | IND | 2,815.3 | primary_exit_type=listing; n_positions=0 |
| 7 | 1 | `no_holders` | `LDK@2007` | LDK Solar Co Ltd | HW | 2,807.2 | primary_exit_type=listing; n_positions=0 |
| 8 | 1 | `no_holders_life_sciences` | `INNV@2021` | InnovAge Holding Corp | LS | 2,796.9 | primary_exit_type=listing; n_positions=0 |
| 9 | 1 | `no_holders_life_sciences` | `2020-velosbio` | VelosBio | LS | 2,750.0 | primary_exit_type=deal; n_positions=0 |
| 10 | 1 | `no_holders_life_sciences` | `2026-orna-therapeutics` | Orna Therapeutics | LS | 2,400.0 | primary_exit_type=deal; n_positions=0 |
| 11 | 1 | `no_holders_life_sciences` | `2026-ajax-therapeutics` | Ajax Therapeutics | LS | 2,300.0 | primary_exit_type=deal; n_positions=0 |
| 12 | 1 | `no_holders_life_sciences` | `2022-affinivax` | Affinivax | LS | 2,100.0 | primary_exit_type=deal; n_positions=0 |
| 13 | 1 | `no_holders_life_sciences` | `2015-cardioxyl-pharmaceuticals` | Cardioxyl Pharmaceuticals | LS | 2,075.0 | primary_exit_type=deal; n_positions=0 |
| 14 | 1 | `no_holders_life_sciences` | `2021-mdlive` | MDLive | LS | 2,028.0 | primary_exit_type=deal; n_positions=0 |
| 15 | 1 | `no_holders` | `2026-listen-labs` | Listen Labs | AI | 2,000.0 | primary_exit_type=deal; n_positions=0 |
| 16 | 1 | `no_holders` | `VOYG@2025` | Voyager Technologies, Inc. | IND | 1,829.9 | primary_exit_type=listing; n_positions=0 |
| 17 | 1 | `no_holders` | `N@2007` | NetSuite | ENT | 1,547.3 | primary_exit_type=listing; n_positions=0 |
| 18 | 1 | `no_holders` | `2026-elisity` | Elisity | SEC | 1,300.0 | primary_exit_type=deal; n_positions=0 |
| 19 | 1 | `no_holders_life_sciences` | `2024-nerio-therapeutics` | Nerio Therapeutics | LS | 1,300.0 | primary_exit_type=deal; n_positions=0 |
| 20 | 1 | `no_holders` | `SEV@2025` | Aptera Motors Corp | LOG | 1,143.0 | primary_exit_type=listing; n_positions=0 |
| 21 | 1 | `no_holders_life_sciences` | `2018-impact-biomedicines` | Impact Biomedicines | LS | 1,100.0 | primary_exit_type=deal; n_positions=0 |
| 22 | 1 | `no_holders_life_sciences` | `2021-protomer-technologies` | Protomer Technologies | LS | 1,000.0 | primary_exit_type=deal; n_positions=0 |
| 23 | 1 | `no_holders_life_sciences` | `2025-idrx` | IDRx | LS | 1,000.0 | primary_exit_type=deal; n_positions=0 |
| 24 | 1 | `no_holders_life_sciences` | `2025-siteone-therapeutics` | SiteOne Therapeutics | LS | 1,000.0 | primary_exit_type=deal; n_positions=0 |
| 25 | 1 | `no_holders_life_sciences` | `2020-preventice-solutions` | Preventice Solutions | LS | 925.0 | primary_exit_type=deal; n_positions=0 |
| 26 | 1 | `no_holders_life_sciences` | `2022-affera` | Affera | LS | 925.0 | primary_exit_type=deal; n_positions=0 |
| 27 | 1 | `no_holders_life_sciences` | `2021-teneobio` | Teneobio | LS | 900.0 | primary_exit_type=deal; n_positions=0 |
| 28 | 1 | `no_holders` | `2021-ekata` | Ekata | SEC | 850.0 | primary_exit_type=deal; n_positions=0 |
| 29 | 1 | `no_holders_life_sciences` | `2023-relievant-medsystems` | Relievant Medsystems | LS | 850.0 | primary_exit_type=deal; n_positions=0 |
| 30 | 1 | `no_holders_life_sciences` | `2024-proteologix` | Proteologix | LS | 850.0 | primary_exit_type=deal; n_positions=0 |
| 31 | 1 | `no_holders` | `PRCH@2020` | Porch Group | ENT | 814.8 | primary_exit_type=listing; n_positions=0 |
| 32 | 1 | `no_holders` | `CROX@2006` | Crocs Inc | IND | 803.7 | primary_exit_type=listing; n_positions=0 |
| 33 | 1 | `no_holders_life_sciences` | `2015-flexus-biosciences` | Flexus Biosciences | LS | 800.0 | primary_exit_type=deal; n_positions=0 |
| 34 | 1 | `no_holders_life_sciences` | `2019-tilos-therapeutics` | Tilos Therapeutics | LS | 773.0 | primary_exit_type=deal; n_positions=0 |
| 35 | 1 | `no_holders_life_sciences` | `2024-escient-pharmaceuticals` | Escient Pharmaceuticals | LS | 750.0 | primary_exit_type=deal; n_positions=0 |
| 36 | 1 | `no_holders_life_sciences` | `2014-seragon-pharmaceuticals` | Seragon Pharmaceuticals | LS | 725.0 | primary_exit_type=deal; n_positions=0 |
| 37 | 1 | `no_holders_life_sciences` | `2017-neotract` | NeoTract | LS | 725.0 | primary_exit_type=deal; n_positions=0 |
| 38 | 1 | `no_holders` | `CNTF@2005` | China Techfaith Wireless Comm | OTH | 713.0 | primary_exit_type=listing; n_positions=0 |
| 39 | 1 | `no_holders` | `MORN@2005` | Morningstar Inc | OTH | 711.3 | primary_exit_type=listing; n_positions=0 |
| 40 | 1 | `no_holders_life_sciences` | `2016-selexys-pharmaceuticals` | Selexys Pharmaceuticals | LS | 665.0 | primary_exit_type=deal; n_positions=0 |
| 41 | 1 | `no_holders` | `LQMT@2002` | Liquidmetal Technologies | IND | 611.5 | primary_exit_type=listing; n_positions=0 |
| 42 | 1 | `no_holders_life_sciences` | `2017-cell-design-labs` | Cell Design Labs | LS | 567.0 | primary_exit_type=deal; n_positions=0 |
| 43 | 1 | `no_holders_life_sciences` | `2021-resolution-bioscience` | Resolution Bioscience | LS | 550.0 | primary_exit_type=deal; n_positions=0 |
| 44 | 1 | `no_holders_life_sciences` | `2021-maverick-therapeutics` | Maverick Therapeutics | LS | 525.0 | primary_exit_type=deal; n_positions=0 |
| 45 | 1 | `no_holders_life_sciences` | `2022-reviral` | ReViral | LS | 525.0 | primary_exit_type=deal; n_positions=0 |
| 46 | 1 | `no_holders_life_sciences` | `2018-augmenix` | Augmenix | LS | 500.0 | primary_exit_type=deal; n_positions=0 |
| 47 | 1 | `no_holders_life_sciences` | `2023-dtx-pharma` | DTx Pharma | LS | 500.0 | primary_exit_type=deal; n_positions=0 |
| 48 | 1 | `no_holders_life_sciences` | `2021-ivantis` | Ivantis | LS | 475.0 | primary_exit_type=deal; n_positions=0 |
| 49 | 1 | `no_holders_life_sciences` | `2019-vertiflex` | Vertiflex | LS | 465.0 | primary_exit_type=deal; n_positions=0 |
| 50 | 1 | `no_holders_life_sciences` | `2021-2nd-md` | 2nd.MD | LS | 460.0 | primary_exit_type=deal; n_positions=0 |
