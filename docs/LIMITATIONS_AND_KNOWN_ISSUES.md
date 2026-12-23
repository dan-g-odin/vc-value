# Limitations, Known Issues & Disclosures (v2.0.0)

This document records known data caveats, disclosed judgment calls left unchanged from the build, the natural-person / `individual_vehicle` holder inventory, and path-mapping notes for auditing.

---

## 1. Standing Data Caveats

- **Failures without final price:** 156 of 450 bankrupt, liquidated, or delisted (`B`/`L`/`D`) listings in `post__outcomes` have no `end` price. They remain `NULL` and are never imputed to `0`.
- **Holder lists are partial:** Principal-stockholder tables typically disclose >=5% beneficial owners. Firm and fund roll-ups are lower-bound floors.
- **Blank funds & missing entry dates:** 4,451 of 6,137 VC-export positions have blank `fund_id` (plus 10 with `-` denoting a firm-level total kept alongside fund rows). Blank funds are never imputed to a firm's nearest vintage.
- **M&A coverage & modelled values:** Acquisition values below $100m are sparse, and many M&A holder values are modelled (`pv`, `sv`, `se`, `sg`). Split roll-ups by `value_basis` and `conf`.
- **Constant-share assumption:** `computed_market_value_usd_m` holds share count constant at the listing level (`equity_value_usd_m * s`) and understates market value where shares were issued post-listing. `computed_hold_*` assumes nothing was sold since listing and is computed only where `proceeds_usd_m` is blank and a post-offering stake exists.
- **Cross-export timing:** `post` v12.7 has data date 2026-10-02, while `ipo` v3.2 is as of 2026-12-11. 88 `post__listings_ref` listings absent from active `ipo__listings` are preserved in `core.post_ipo` and logged in `data/orphans.csv`.
- **Check 1 in `docs/build_log.md`:** Check 1 reports `FAIL` because `core.firms` (4,331) and `core.positions` (14,995) include the 2,396 supplement firms and 8,858 supplement positions on top of the raw VC export counts (1,935 firms and 6,137 positions). All 9 core tables match their combined source + supplement counts exactly; see `docs/build_summary.json`.
- **Remaining lower-tier gaps:** All 1,809 Tier-1 zero-holder gaps in `data/gaps.csv` have been reviewed and skipped (`inputs/gaps_reviewed_skipped.csv`). Unskipped lower-priority gaps remain in `data/gaps.csv`: Tier 2 (23,713), Tier 3 (3,558), Tier 4 (68), and Tier 5 (155).

---

## 2. Disclosed Known Issues & Judgment Calls Left Unchanged

The following edge cases and medium-confidence mapping judgments were disclosed during batch reviews and are intentionally preserved unchanged for auditability rather than silently rewritten:

1. **`IMTV@2000` (Cisco Systems):** Cisco does not appear in the principal stockholders table of the final prospectus and is therefore absent from `positions.csv` for `IMTV@2000`.
2. **Bank of America Ventures firm-ID split:** Earlier and later supplement rows split Bank of America Ventures entities across firm IDs, including `SUP08806` mapped to `new:bankamerica-ventures`.
3. **SoftVen No. 2 split:** Holdings of SoftVen No. 2 are split across records rather than merged under a single firm ID.
4. **PAULA Financial ESOP (`SUP07585`):** Retained as recorded in `supplements_positions.csv`.
5. **`SUP08397` before-stake rounding:** Minor rounding difference in the recorded pre-offering stake percentage left as filed.
6. **`SUP08686` (Equitable) before-stake rounding:** Recorded as `1.4941%` vs half-up rounding `1.4940%`.
7. **`SUP08844` (Telik / Alta V Limited Partnership) firm-ID split:** Mapped to `burr-egan-deleage` (consistent with later Burr, Egan, Deleage rows such as `SUP08154`), whereas earlier Alta V row `SUP00957` (and two earlier Burr Egan rows) are mapped to `alta-partners`.
8. **Family limited partnerships in direct listings (`TTRX@2025`):** `ANC Carlson Family LP` (`SUP08856`) and `YJA Investment Family LP` (`SUP08857`) were recorded following the earlier `Bonderman Family Limited Partnership` precedent, while founder/CEO Bradley Burnam's sole-member vehicle (`BEB Holdings`) was excluded.
9. **`TEMPB@1996` (Sabratek) denominator & footnotes:** `SUP08850` uses the prospectus outstanding share counts (5,179,712 before / 7,679,712 after) rather than the unexplained ~1,019,000-share larger denominator implied by printed table percentages; PSF HealthCare Fund and The Pharmaceutical/Medical Technology Fund appeared only in a director's footnote and were excluded.
10. **`TELK@2000` (Telik) cover vs holder-table share base:** Uses the holder-table share bases (16,150,059 before / 21,150,059 after); the cover total of 21,766,614 includes 616,555 unattributed post-June-2000 option exercises.
11. **`XNPT@2005` (XenoPort) Series D dividend reserve:** Share bases (14,227,161 before / 19,227,161 after) exclude 43,938 shares reserved for Series D stock dividends payable at closing.
12. **Date-ordering flags & private-capital disagreements:** 18 date-ordering flags (17 `founded_after_first_round`, 1 `last_private_ge_exit`) and 935 pairwise private-capital disagreements (>20% across `fr`, `ipo`, `ma`) are preserved and logged in `data/conflicts.csv`.

---

## 3. Natural-Person & `individual_vehicle` Holder Inventory

The v1.1.0 public release omitted natural-person holder lines. In v2.0.0, source rows from the VC export (`vc` v2.7) are preserved verbatim without silent deletion.

`core.firms` contains **46 firms** covering **49 positions** with `holder_type = 'individual_vehicle'` (all originating from `src_export = 'vc'`). None were dropped; users wishing to restrict strictly to institutional entities can filter `holder_type != 'individual_vehicle'` (or inspect the sub-categories below).

### Summary Classification (46 firms, 49 positions)

| Sub-category | Firms | Positions | Notes |
|---|---:|---:|---|
| **Direct natural-person holder row** | 1 | 1 | `fam:founders-bhavin-shah-306-163-and-vaibhav-nivargi` (`R02509`, Moveworks) — explicitly names two individual founders in the firm name. |
| **Named individual / family trusts** | 14 | 16 | Revocable, irrevocable, living, and family trusts (e.g. Bechtolsheim Family Trust, David R. Cheriton 2010 Irrevocable Trust, Muneer A. Satter trusts [3 positions], Schwab Living Trust, Doudna Cate Living Trust). |
| **Family limited partnership** | 1 | 1 | `wallace-family-partnership` (`R04652`, RSP Permian). |
| **Personal / founder / individual holding vehicles** | 30 | 31 | Legal entities (LLCs, Ltds, GmbHs, B.V.s, SAS, AB, Corp, Partnerships) controlled by individuals or founders. Two (`thomast`, `vaizra-ventures`) name a natural person in `holder_as_filed` alongside the legal entity. |
| **Total (`holder_type = 'individual_vehicle'`)** | **46** | **49** | All from `vc` v2.7. |

### Full Inventory

| `firm_id` | Name | Sub-category | Position(s) (`rel_id`: `company_id`) | `holder_as_filed` |
|---|---|---|---|---|
| `fam:founders-bhavin-shah-306-163-and-vaibhav-nivargi` | founders Bhavin Shah 306,163 and Vaibhav Nivargi | Direct natural-person | `R02509`: `moveworks` | *(blank)* |
| `alumbrera-trust` | Alumbrera Trust | Named trust | `R05013`: `independence-contract-drilling` | Carey Trustees Limited as Trustee for the Alumbrera Trust |
| `bechtolsheim-family-trust` | Bechtolsheim Family Trust | Named trust | `R04873`: `arista-networks` | The Bechtolsheim Family Trust |
| `cheriton-2010-trust` | David R. Cheriton 2010 Irrevocable Trust | Named trust | `R04872`: `arista-networks` | The 2010 David R. Cheriton Irrevocable Trust dtd July 27, 2010 |
| `churchill-trust` | Churchill Trust | Named trust | `R04796`: `recro-pharma-inc` | Churchill Trust |
| `cleary-saito-family-trust` | Cleary-Saito Family Trust | Named trust | `R04691`: `corium-international` | Gary W. Cleary and Nobuko Saito Cleary, Trustees of the Cleary-Saito Family Trust U/D/T dated September 4, 1996 |
| `doudna-cate-living-trust` | James and Jennifer Doudna Cate Living Trust | Named trust | `R04607`: `caribou-biosciences-inc` | James and Jennifer Doudna Cate Living Trust DTD 01/02/2014 |
| `dyett-family-trust` | Dyett Family Trust | Named trust | `R04947`: `zs-pharma` | Entities affiliated with John Dyett *(vehicle: Salem ZS Investors, LLC)* |
| `li-cui-family-trust` | The Li and Cui Family Trust | Named trust | `R06003`: `blossomhill-therapeutics-inc` | J. Jean Cui, Ph.D. and Y. Peter Li, Ph.D., MBA and related affiliates *(vehicles: The Li and Cui Family Trust; RongShan, LLC)* |
| `lyda-hunt-bunker-trust` | Lyda Hunt – Bunker Trust | Named trust | `R06077`: `mobia-medical-inc` | Lyda Hunt – Bunker Trust – Elizabeth H Curnes |
| `muneer-satter-trusts` | Muneer A. Satter trusts | Named trust | `R04820`: `akebia-therapeutics`; `R04854`: `vital-therapies`; `R05033`: `tokai-pharmaceuticals` | Trusts and Other Entities Affiliated with Muneer A. Satter |
| `schwab-living-trust` | The Charles and Helen Schwab Living Trust | Named trust | `R04601`: `eargo-inc` | The Charles and Helen Schwab Living Trust U/A DTD 11/22/1985 |
| `standard-nuclear-trust` | Standard Nuclear Trust | Named trust | `R06052`: `standard-nuclear-inc` | Standard Nuclear Trust |
| `stemmer-2012-trusts` | Stemmer 2012 Irrevocable Trusts | Named trust | `R04816`: `versartis` | Michael Harazin, Trustee *(vehicles: Shannon Stemmer / Arthur Stemmer 2012 Irrevocable Trusts)* |
| `ullal-2000-trust` | Ullal 2000 Trust | Named trust | `R04874`: `arista-networks` | The 2000 Ullal Trust dated February 15, 2000 |
| `wallace-family-partnership` | Wallace Family Partnership | Family LP | `R04652`: `rsp-permian` | Wallace Family Partnership, LP |
| `at-impf` | AT Impf | Holding vehicle | `R05917`: `biontech-se` | AT Impf GmbH |
| `avantalion` | AvantaLion | Holding vehicle | `R04842`: `ikang-healthcare-group` | AvantaLion, LLC |
| `binary-sky` | Binary Sky | Holding vehicle | `R06045`: `dsc-holdings-ltd` | Binary Sky Limited |
| `biotech-avenir` | Biotech Avenir | Holding vehicle | `R05875`: `genfit-s-a` | Biotech Avenir SAS |
| `cascadia-holdings` | Cascadia Holdings | Holding vehicle | `R04646`: `high-roller-technologies-inc` | Cascadia Holdings Limited |
| `ddfs` | DDFS | Holding vehicle | `R04709`: `santander-consumer-usa-hold` | DDFS LLC |
| `easy-benefit-investment` | Easy Benefit Investment | Holding vehicle | `R05924`: `genetron` | EASY BENEFIT INVESTMENT LIMITED and its affiliated entity |
| `edgewater-partner-holdings` | Edgewater Partner Holdings | Holding vehicle | `R05910`: `anchiano-therapeutics` | Edgewater Partner Holdings Ltd. |
| `gold-partner-consultants` | Gold Partner Consultants | Holding vehicle | `R04841`: `ikang-healthcare-group` | Gold Partner Consultants Limited |
| `gracell-venture-holdings` | Gracell Venture Holdings | Holding vehicle | `R05926`: `gracell-biotechnologies` | Gracell Venture Holdings Limited |
| `hgh-holdings` | HGH Holdings | Holding vehicle | `R06057`: `epwk-holdings-ltd` | HGH Holdings Limited |
| `hzn-holdings` | HZN Holdings | Holding vehicle | `R06058`: `epwk-holdings-ltd` | HZN Holdings Limited |
| `ibp-investment-holdings` | IBP Investment Holdings | Holding vehicle | `R04778`: `installed-building-products` | IBP Investment Holdings, LLC *(note: controlled by Jeff Edwards; an Oaktree entity holds preferred units)* |
| `jhj-voskamp-participaties` | J.H.J. Voskamp Participaties | Holding vehicle | `R05040`: `proqr-therapeutics` | J.H.J. Voskamp Participaties B.V. |
| `jubilee-set-investments` | Jubilee Set Investments | Holding vehicle | `R05877`: `aesthetic-medical-international-holdings-group-ltd` | Jubilee Set Investments Limited |
| `legendman-investments` | Legendman Investments | Holding vehicle | `R04649`: `high-roller-technologies-inc` | Legendman Investments Limited |
| `medine` | Medine | Holding vehicle | `R05918`: `biontech-se` | Medine GmbH |
| `neolync-holdings` | Neolync Holdings | Holding vehicle | `R05896`: `exyn-technologies-inc` | Neolync Holdings Ltd |
| `oeh-invest` | OEH Invest | Holding vehicle | `R04647`: `high-roller-technologies-inc` | OEH Invest AB |
| `pengai-hospital-management` | Pengai Hospital Management | Holding vehicle | `R05880`: `aesthetic-medical-international-holdings-group-ltd` | Pengai Hospital Management Corporation |
| `quotient-biodiagnostics-group` | Quotient Biodiagnostics Group | Holding vehicle | `R04855`: `quotient-ltd` | QBDG |
| `rice-partners` | Rice Partners | Holding vehicle | `R04712`, `R04713`: `rice-energy` | Rice Partners; Rice Holdings |
| `seefar-global-holdings` | Seefar Global Holdings | Holding vehicle | `R05876`: `aesthetic-medical-international-holdings-group-ltd` | Seefar Global Holdings Limited |
| `shanghaimed` | ShanghaiMed | Holding vehicle | `R04837`: `ikang-healthcare-group` | ShanghaiMed, Inc. |
| `thomast` | THOMAST | Holding vehicle | `R06098`: `bambusa-therapeutics-inc` | Entities Affiliated with Thomas Strüngmann, Ph.D. *(vehicles: THOMAST GmbH; Salzufer Holding Inc.)* |
| `tnhc-partners` | TNHC Partners | Holding vehicle | `R04747`: `new-home-co` | TNHC Partners LLC |
| `top-fortune-win` | Top Fortune Win | Holding vehicle | `R04836`: `ikang-healthcare-group` | Top Fortune Win Ltd. |
| `vaizra-ventures` | Vaizra Ventures | Holding vehicle | `R05094`: `macrocure-ltd` | Vaizra Ventures Ltd. and Viatcheslav Mirilashvili |
| `yphl-holdings` | YPHL Holdings | Holding vehicle | `R06059`: `epwk-holdings-ltd` | YPHL Holdings Limited |
| `zygtech` | Zygtech | Holding vehicle | `R04997`: `avalanche-biotechnologies` | Zygtech, LLC |

---

## 4. Build-Environment Path Mapping

Generated audit files in `docs/` (`build_log.md`, `release_log.md`, `build_summary.json`) are preserved byte-identical from the original build box and reference `/workspace/investment_db/`. In this repository, those paths map as follows:

| Original Build-Box Path | Repository Path |
|---|---|
| `/workspace/investment_db/2026-12-21/*.csv` | `data/*.csv` (and `docs/dictionary.csv`) |
| `/workspace/investment_db/2026-12-21/investment_performance.duckdb` | `database/investment_performance.duckdb` |
| `/workspace/investment_db/pipeline/` | `pipeline/` |
| `/workspace/investment_db/raw_exports/` | `inputs/raw_exports/` |
| `/workspace/investment_db/raw_supplements/vc-value-v1.1.0/` | `inputs/vc-value-v1.1.0/` |
| `/workspace/investment_db/supplements_*_source.csv` | `inputs/supplements_*_source.csv` |
| `/workspace/investment_db/overrides_source.csv` | `inputs/overrides_source.csv` |
| `/workspace/investment_db/audit_verifications.json` | `inputs/audit_verifications.json` |
| `/workspace/investment_db/gaps_reviewed_skipped.csv` | `inputs/gaps_reviewed_skipped.csv` |
