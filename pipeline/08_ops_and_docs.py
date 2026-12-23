"""Step 08: Build ops tables (overrides, supplements, conflicts, orphans, gaps, build_log, release_log) and export all deliverables."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import duckdb

from common import BUILD_DATE, export_query_to_csv


def build_ops_and_export(con: duckdb.DuckDBPyConnection, out_dir: str, raw_summary: dict[str, Any], version_diff: dict[str, Any] | None = None) -> dict[str, Any]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # 1. Empty schema-ready overrides & supplements tables (Section 7; no external research before build passes)
    # ops.overrides is populated by 08c_apply_overrides.py before views/ops

    # ops.supplements_benchmarks and ops.supplements_funds are populated by 01c_load_supplements.py

    # 2. ops.conflicts
    con.execute("DROP TABLE IF EXISTS ops.conflicts;")
    con.execute("""
        CREATE TABLE ops.conflicts (
            conflict_type VARCHAR,
            entity_table VARCHAR,
            entity_key VARCHAR,
            field_name VARCHAR,
            source_a VARCHAR,
            value_a VARCHAR,
            source_b VARCHAR,
            value_b VARCHAR,
            owner_used VARCHAR,
            detail VARCHAR
        );
    """)

    # 2a. Private capital raised >20% conflicts across fr, ipo, ma
    con.execute("""
        INSERT INTO ops.conflicts
        SELECT
            'private_capital_gt20pct',
            'core.companies',
            company_id,
            'private_capital_usd_m',
            'fr__company_totals.raised_usd_m',
            CAST(private_capital_fr_usd_m AS VARCHAR),
            'ipo__profile.capital_raised_usd_m',
            CAST(private_capital_ipo_usd_m AS VARCHAR),
            COALESCE(private_capital_src, ''),
            'diff_pct=' || CAST(ROUND(100.0 * ABS(private_capital_fr_usd_m - private_capital_ipo_usd_m) / GREATEST(private_capital_fr_usd_m, private_capital_ipo_usd_m), 2) AS VARCHAR)
        FROM core.companies
        WHERE private_capital_fr_usd_m IS NOT NULL
          AND private_capital_ipo_usd_m IS NOT NULL
          AND GREATEST(private_capital_fr_usd_m, private_capital_ipo_usd_m) > 0
          AND ABS(private_capital_fr_usd_m - private_capital_ipo_usd_m) / GREATEST(private_capital_fr_usd_m, private_capital_ipo_usd_m) > 0.20;
    """)
    con.execute("""
        INSERT INTO ops.conflicts
        SELECT
            'private_capital_gt20pct',
            'core.companies',
            company_id,
            'private_capital_usd_m',
            'fr__company_totals.raised_usd_m',
            CAST(private_capital_fr_usd_m AS VARCHAR),
            'ma__deals.capital_raised_usd_m',
            CAST(private_capital_ma_usd_m AS VARCHAR),
            COALESCE(private_capital_src, ''),
            'diff_pct=' || CAST(ROUND(100.0 * ABS(private_capital_fr_usd_m - private_capital_ma_usd_m) / GREATEST(private_capital_fr_usd_m, private_capital_ma_usd_m), 2) AS VARCHAR)
        FROM core.companies
        WHERE private_capital_fr_usd_m IS NOT NULL
          AND private_capital_ma_usd_m IS NOT NULL
          AND GREATEST(private_capital_fr_usd_m, private_capital_ma_usd_m) > 0
          AND ABS(private_capital_fr_usd_m - private_capital_ma_usd_m) / GREATEST(private_capital_fr_usd_m, private_capital_ma_usd_m) > 0.20;
    """)
    con.execute("""
        INSERT INTO ops.conflicts
        SELECT
            'private_capital_gt20pct',
            'core.companies',
            company_id,
            'private_capital_usd_m',
            'ipo__profile.capital_raised_usd_m',
            CAST(private_capital_ipo_usd_m AS VARCHAR),
            'ma__deals.capital_raised_usd_m',
            CAST(private_capital_ma_usd_m AS VARCHAR),
            COALESCE(private_capital_src, ''),
            'diff_pct=' || CAST(ROUND(100.0 * ABS(private_capital_ipo_usd_m - private_capital_ma_usd_m) / GREATEST(private_capital_ipo_usd_m, private_capital_ma_usd_m), 2) AS VARCHAR)
        FROM core.companies
        WHERE private_capital_ipo_usd_m IS NOT NULL
          AND private_capital_ma_usd_m IS NOT NULL
          AND GREATEST(private_capital_ipo_usd_m, private_capital_ma_usd_m) > 0
          AND ABS(private_capital_ipo_usd_m - private_capital_ma_usd_m) / GREATEST(private_capital_ipo_usd_m, private_capital_ma_usd_m) > 0.20;
    """)

    # 2b. Check 4: Offer price mismatch post__listings_ref.offer_used_usd vs ipo__terms.offer_price_usd
    con.execute("""
        INSERT INTO ops.conflicts
        SELECT
            'offer_price_mismatch',
            'core.listings',
            ref.listing_id,
            'offer_price_usd',
            'ipo__terms.offer_price_usd',
            CAST(TRY_CAST(NULLIF(TRIM(t.offer_price_usd), '') AS DOUBLE) AS VARCHAR),
            'post__listings_ref.offer_used_usd',
            CAST(TRY_CAST(NULLIF(TRIM(ref.offer_used_usd), '') AS DOUBLE) AS VARCHAR),
            'ipo__terms.offer_price_usd',
            'abs_diff=' || CAST(ROUND(ABS(TRY_CAST(NULLIF(TRIM(t.offer_price_usd), '') AS DOUBLE) - TRY_CAST(NULLIF(TRIM(ref.offer_used_usd), '') AS DOUBLE)), 6) AS VARCHAR)
        FROM raw.post__listings_ref ref
        JOIN raw.ipo__terms t ON ref.listing_id = t.listing_id
        WHERE TRY_CAST(NULLIF(TRIM(t.offer_price_usd), '') AS DOUBLE) IS NOT NULL
          AND TRY_CAST(NULLIF(TRIM(ref.offer_used_usd), '') AS DOUBLE) IS NOT NULL
          AND ABS(TRY_CAST(NULLIF(TRIM(t.offer_price_usd), '') AS DOUBLE) - TRY_CAST(NULLIF(TRIM(ref.offer_used_usd), '') AS DOUBLE)) > 1e-4;
    """)

    # 2c. Check 5: Return cross-check > 1% (px * f / offer vs s)
    con.execute("""
        INSERT INTO ops.conflicts
        SELECT
            'return_crosscheck_gt1pct',
            'core.post_ipo',
            listing_id || '::' || horizon_code,
            'stock_multiple_s',
            'post__returns.s',
            CAST(stock_multiple_s AS VARCHAR),
            'computed(px*f/offer)',
            CAST(computed_s_from_px_f AS VARCHAR),
            'post__returns.s',
            'rel_diff_pct=' || CAST(ROUND(100.0 * ABS(computed_s_from_px_f - stock_multiple_s) / NULLIF(ABS(stock_multiple_s), 0), 3) AS VARCHAR)
        FROM core.post_ipo
        WHERE stock_multiple_s IS NOT NULL
          AND stock_multiple_s > 0
          AND computed_s_from_px_f IS NOT NULL
          AND ABS(computed_s_from_px_f - stock_multiple_s) / ABS(stock_multiple_s) > 0.01;
    """)

    # 2d. Check 6: Combined holder stake after offering > 100% per company (excluding firm-level '-' summary rows)
    con.execute("""
        INSERT INTO ops.conflicts
        SELECT
            'combined_stake_gt100pct',
            'core.positions',
            company_id || '::' || COALESCE(exit_ref, ''),
            'stake_after_pct',
            'SUM(stake_after_pct)',
            CAST(ROUND(SUM(stake_after_pct), 4) AS VARCHAR),
            'limit',
            '100.0',
            'core.positions (unmodified)',
            'n_rows=' || CAST(COUNT(*) AS VARCHAR)
        FROM core.positions
        WHERE stake_after_pct IS NOT NULL
          AND COALESCE(fund_id, '') != '-'
        GROUP BY company_id, exit_ref
        HAVING SUM(stake_after_pct) > 100.0001;
    """)

    # 2e. Check 7: Date-ordering violations
    con.execute("""
        INSERT INTO ops.conflicts
        SELECT
            'date_order_founded_after_first_round',
            'core.companies',
            c.company_id,
            'founded_year',
            'core.companies.founded_year',
            CAST(c.founded_year AS VARCHAR),
            'MIN(core.rounds.close_date)',
            MIN(r.close_date),
            'unmodified',
            'founded_year > first_round_year'
        FROM core.companies c
        JOIN core.rounds r ON c.company_id = r.company_id
        WHERE c.founded_year IS NOT NULL
          AND r.close_date IS NOT NULL
          AND TRY_CAST(SUBSTR(r.close_date, 1, 4) AS INTEGER) IS NOT NULL
        GROUP BY c.company_id, c.founded_year
        HAVING c.founded_year > MIN(TRY_CAST(SUBSTR(r.close_date, 1, 4) AS INTEGER));
    """)
    con.execute("""
        INSERT INTO ops.conflicts
        SELECT
            'date_order_last_private_ge_exit',
            'core.rounds',
            r.round_id,
            'close_date',
            'core.rounds.close_date',
            r.close_date,
            'core.companies.primary_exit_date',
            c.primary_exit_date,
            'unmodified',
            'round close_date >= primary_exit_date'
        FROM core.rounds r
        JOIN core.companies c ON r.company_id = c.company_id
        WHERE r.close_date IS NOT NULL
          AND c.primary_exit_date IS NOT NULL
          AND LENGTH(r.close_date) = 10
          AND LENGTH(c.primary_exit_date) = 10
          AND r.close_date >= c.primary_exit_date;
    """)
    con.execute("""
        INSERT INTO ops.conflicts
        SELECT
            'date_order_exit_after_horizon',
            'core.post_ipo',
            p.listing_id || '::' || p.horizon_code,
            'horizon_date',
            'core.listings.listing_date',
            l.listing_date,
            'core.post_ipo.horizon_date',
            p.horizon_date,
            'unmodified',
            'listing_date > horizon_date'
        FROM core.post_ipo p
        JOIN core.listings l ON p.listing_id = l.listing_id
        WHERE l.listing_date IS NOT NULL
          AND p.horizon_date IS NOT NULL
          AND LENGTH(l.listing_date) = 10
          AND LENGTH(p.horizon_date) = 10
          AND l.listing_date > p.horizon_date;
    """)

    # 2f. Section 8.A.3: Unexplained version removals or material value overwrites
    con.execute('''
        INSERT INTO ops.conflicts
        SELECT
            CASE WHEN change_kind = 'row_removed' THEN 'unexplained_version_removal' ELSE 'unexplained_version_change' END,
            'raw.' || table_name,
            row_key,
            field_name,
            prefix || '_v' || old_version,
            old_value,
            prefix || '_v' || new_version,
            new_value,
            prefix || '_v' || new_version,
            'no stated reason in prov/id_changes/note'
        FROM ops.version_material_changes
        WHERE explained = FALSE;
    ''')

    # 3. ops.orphans
    con.execute("DROP TABLE IF EXISTS ops.orphans;")
    con.execute("""
        CREATE TABLE ops.orphans (
            child_table VARCHAR,
            child_key VARCHAR,
            parent_table VARCHAR,
            missing_parent_key VARCHAR,
            reason VARCHAR
        );
    """)
    con.execute("""
        INSERT INTO ops.orphans
        SELECT
            'core.post_ipo',
            p.listing_id || '::' || p.horizon_code,
            'core.listings',
            p.listing_id,
            'post_listing_not_in_active_ipo'
        FROM core.post_ipo p
        LEFT JOIN core.listings l ON p.listing_id = l.listing_id
        WHERE l.listing_id IS NULL;
    """)
    con.execute("""
        INSERT INTO ops.orphans
        SELECT
            'core.positions',
            p.rel_id,
            'core.listings|core.deals',
            COALESCE(p.exit_ref, ''),
            CASE WHEN p.exit_ref = '-' THEN 'placeholder_dash_no_exit_ref' ELSE 'exit_ref_not_in_active_ipo_or_ma' END
        FROM core.positions p
        LEFT JOIN core.listings l ON p.exit_ref = l.listing_id
        LEFT JOIN core.deals d ON p.exit_ref = d.deal_id
        WHERE l.listing_id IS NULL AND d.deal_id IS NULL;
    """)
    con.execute("""
        INSERT INTO ops.orphans
        SELECT
            'core.rounds',
            r.round_id,
            'core.companies',
            r.company_id,
            'company_id_not_in_core_companies'
        FROM core.rounds r
        LEFT JOIN core.companies c ON r.company_id = c.company_id
        WHERE c.company_id IS NULL;
    """)
    con.execute("""
        INSERT INTO ops.orphans
        SELECT
            'core.round_investors',
            ri.round_investor_id,
            'core.rounds',
            ri.round_id,
            'round_id_not_in_core_rounds'
        FROM core.round_investors ri
        LEFT JOIN core.rounds r ON ri.round_id = r.round_id
        WHERE r.round_id IS NULL;
    """)
    con.execute("""
        INSERT INTO ops.orphans
        SELECT
            'core.round_investors',
            ri.round_investor_id,
            'core.firms',
            ri.firm_id,
            'firm_id_not_in_core_firms'
        FROM core.round_investors ri
        LEFT JOIN core.firms f ON ri.firm_id = f.firm_id
        WHERE ri.firm_id IS NOT NULL AND f.firm_id IS NULL;
    """)

    # 4. ops.gaps (priority queue per Section 8.B, ranked by exit value at stake)
    con.execute("DROP TABLE IF EXISTS ops.gaps;")
    con.execute("""
        CREATE TABLE ops.gaps (
            priority_tier INTEGER,
            gap_category VARCHAR,
            entity_table VARCHAR,
            entity_key VARCHAR,
            company_id VARCHAR,
            company_name VARCHAR,
            sector_group VARCHAR,
            exit_value_usd_m DOUBLE,
            detail VARCHAR
        );
    """)
    con.execute("""
        INSERT INTO ops.gaps
        SELECT
            1,
            CASE WHEN UPPER(COALESCE(sector_group, '')) = 'LS' OR LOWER(COALESCE(sector_group, '')) LIKE '%health%' OR LOWER(COALESCE(sector_group, '')) LIKE '%bio%' OR LOWER(COALESCE(sector_group, '')) LIKE '%life%'
                 THEN 'no_holders_life_sciences' ELSE 'no_holders' END,
            'views.company_panel',
            primary_exit_ref,
            company_id,
            name,
            sector_group,
            primary_exit_value_usd_m,
            'primary_exit_type=' || COALESCE(primary_exit_type, '') || '; n_positions=0'
        FROM views.company_panel
        WHERE primary_exit_ref IS NOT NULL AND n_positions = 0;
    """)
    con.execute("""
        INSERT INTO ops.gaps
        SELECT
            2,
            'position_no_fund',
            'core.positions',
            p.rel_id,
            p.company_id,
            c.name,
            c.sector_group,
            COALESCE(l.equity_value_usd_m, d.value_usd_m),
            'firm_id=' || COALESCE(p.firm_id, '') || '; stake_pct=' || COALESCE(CAST(p.stake_pct AS VARCHAR), '')
        FROM core.positions p
        LEFT JOIN core.companies c ON p.company_id = c.company_id
        LEFT JOIN core.listings l ON p.exit_ref = l.listing_id
        LEFT JOIN core.deals d ON p.exit_ref = d.deal_id
        WHERE p.fund_id IS NULL;
    """)
    con.execute("""
        INSERT INTO ops.gaps
        SELECT
            2,
            'position_no_entry',
            'core.positions',
            p.rel_id,
            p.company_id,
            c.name,
            c.sector_group,
            COALESCE(l.equity_value_usd_m, d.value_usd_m),
            'firm_id=' || COALESCE(p.firm_id, '') || '; fund_id=' || COALESCE(p.fund_id, '')
        FROM core.positions p
        LEFT JOIN core.companies c ON p.company_id = c.company_id
        LEFT JOIN core.listings l ON p.exit_ref = l.listing_id
        LEFT JOIN core.deals d ON p.exit_ref = d.deal_id
        WHERE p.entry_round IS NULL AND p.entry_date IS NULL;
    """)
    con.execute("""
        INSERT INTO ops.gaps
        SELECT
            3,
            CASE WHEN private_capital_conflict_gt20pct THEN 'incomplete_rounds_capital_conflict_gt20pct' ELSE 'incomplete_rounds' END,
            'core.companies',
            company_id,
            company_id,
            name,
            sector_group,
            primary_exit_value_usd_m,
            'fr_depth=' || COALESCE(fr_depth, 'blank') || '; cap_conflict=' || CAST(private_capital_conflict_gt20pct AS VARCHAR)
        FROM views.company_panel
        WHERE COALESCE(fr_depth, '') != 'F';
    """)
    con.execute("""
        INSERT INTO ops.gaps
        SELECT
            4,
            'ma_below_100m',
            'core.deals',
            d.deal_id,
            d.company_id,
            d.name,
            d.sector_group,
            d.value_usd_m,
            'acquirer=' || COALESCE(d.acquirer, '') || '; scope=' || COALESCE(d.value_scope, '')
        FROM core.deals d
        WHERE d.value_usd_m IS NOT NULL AND d.value_usd_m < 100.0;
    """)
    con.execute("""
        INSERT INTO ops.gaps
        SELECT
            4,
            'ma_modelled_position_value',
            'core.positions',
            p.rel_id,
            p.company_id,
            c.name,
            c.sector_group,
            d.value_usd_m,
            'firm_id=' || COALESCE(p.firm_id, '') || '; proceeds_basis=' || COALESCE(p.proceeds_basis, '')
        FROM core.positions p
        JOIN core.deals d ON p.exit_ref = d.deal_id
        LEFT JOIN core.companies c ON p.company_id = c.company_id
        WHERE p.value_basis = 'modelled';
    """)
    con.execute("""
        INSERT INTO ops.gaps
        SELECT
            5,
            'failure_no_end_price',
            'core.listings',
            l.listing_id,
            l.company_id,
            l.name,
            l.sector_group,
            l.equity_value_usd_m,
            'outcome=' || COALESCE(l.outcome, '') || '; end_date=' || COALESCE(l.end_date, '')
        FROM core.listings l
        LEFT JOIN core.post_ipo p ON l.listing_id = p.listing_id AND p.horizon_code = 'end'
        WHERE l.outcome IN ('B', 'L', 'D')
          AND (p.quoted_price_usd IS NULL);
    """)

    # 5. ops.build_log and ops.release_log tables
    con.execute("DROP TABLE IF EXISTS ops.build_log;")
    con.execute("""
        CREATE TABLE ops.build_log (
            build_date VARCHAR,
            stage VARCHAR,
            item VARCHAR,
            status VARCHAR,
            metric VARCHAR,
            detail VARCHAR
        );
    """)
    con.execute("DROP TABLE IF EXISTS ops.release_log;")
    con.execute("""
        CREATE TABLE ops.release_log (
            release_date VARCHAR,
            change_type VARCHAR,
            summary VARCHAR
        );
    """)
    active_desc = ", ".join(f"{p} v{info['version']}" for p, info in sorted(raw_summary["exports"].items()))
    con.execute(
        "INSERT INTO ops.release_log VALUES (?, ?, ?)",
        [BUILD_DATE, "release_build", f"Active 5-export build: {active_desc}"],
    )
    if version_diff:
        for up in version_diff.get("upgrades", []):
            con.execute(
                "INSERT INTO ops.release_log VALUES (?, ?, ?)",
                [BUILD_DATE, "export_upgrade",
                 f"{up['prefix']} upgraded v{up['old_version']} ({up['old_as_of']}) -> v{up['new_version']} ({up['new_as_of']}); unexplained_material_changes={up['unexplained_count']}"],
            )

    # 6. Export all 9 core tables + 2 views + ops CSVs deterministically
    exports_spec = [
        ("companies.csv", "SELECT * FROM core.companies ORDER BY company_id"),
        ("rounds.csv", "SELECT * FROM core.rounds ORDER BY round_id"),
        ("round_investors.csv", "SELECT * FROM core.round_investors ORDER BY round_investor_id"),
        ("listings.csv", "SELECT * FROM core.listings ORDER BY listing_id"),
        ("post_ipo.csv", "SELECT * FROM core.post_ipo ORDER BY listing_id, horizon_code"),
        ("deals.csv", "SELECT * FROM core.deals ORDER BY deal_id"),
        ("firms.csv", "SELECT * FROM core.firms ORDER BY firm_id"),
        ("funds.csv", "SELECT * FROM core.funds ORDER BY fund_id"),
        ("positions.csv", "SELECT * FROM core.positions ORDER BY rel_id"),
        ("company_panel.csv", "SELECT * FROM views.company_panel ORDER BY company_id"),
        ("position_panel.csv", "SELECT * FROM views.position_panel ORDER BY rel_id"),
        ("benchmark_series.csv", "SELECT * FROM views.benchmark_series ORDER BY benchmark_code, date"),
        ("conflicts.csv", "SELECT * FROM ops.conflicts ORDER BY conflict_type, entity_table, entity_key, field_name, source_a, source_b"),
        ("gaps.csv", "SELECT * FROM ops.gaps ORDER BY priority_tier ASC, exit_value_usd_m DESC NULLS LAST, gap_category, entity_key"),
        ("orphans.csv", "SELECT * FROM ops.orphans ORDER BY child_table, child_key, parent_table"),
        ("overrides.csv", "SELECT * FROM ops.overrides ORDER BY table_name, key_value, column_name"),
        ("supplements_benchmarks.csv", "SELECT * FROM ops.supplements_benchmarks ORDER BY benchmark_code, date"),
        ("supplements_funds.csv", "SELECT * FROM ops.supplements_funds ORDER BY fund_id, field"),
        ("supplements_firms.csv", "SELECT * FROM ops.supplements_firms ORDER BY firm_id"),
        ("supplements_positions.csv", "SELECT * FROM ops.supplements_positions ORDER BY rel_id"),
    ]

    counts = {}
    for fname, sql in exports_spec:
        counts[fname] = export_query_to_csv(con, sql, str(out / fname))

    # 7. Generate dictionary.csv (t, c, def, src)
    _write_dictionary(con, str(out / "dictionary.csv"))

    # 8. Generate README.md and release_log.md
    _write_readme(con, str(out / "README.md"), raw_summary, counts, version_diff)
    _write_release_log(con, str(out / "release_log.md"), raw_summary, counts, version_diff)

    return counts


def _write_dictionary(con: duckdb.DuckDBPyConnection, path: str) -> None:
    raw_defs: dict[str, tuple[str, str]] = {}
    for p in ("ipo", "post", "ma", "fr", "vc"):
        rows = con.execute(f'SELECT t, c, def, codes FROM raw."{p}__dict"').fetchall()
        for t, c, d, codes in rows:
            txt = d or ""
            if codes:
                txt = f"{txt} [codes: {codes}]"
            raw_defs[f"{p}__{t}.{c}"] = (txt, f"raw.{p}__{t}.{c}")
            raw_defs.setdefault(c, (txt, f"raw.{p}__{t}.{c}"))

    explicit: dict[str, tuple[str, str]] = {
        "src_export": ("Source export prefix owning this row", "pipeline metadata"),
        "src_version": ("Version of the owning source export from manifest.json", "manifest.json"),
        "src_table": ("Source raw table name owning this row", "pipeline metadata"),
        "src_key": ("Primary key value in the owning source table", "pipeline metadata"),
        "private_capital_usd_m": ("Assembled total private capital raised (US$m) per Section 4 ownership hierarchy", "COALESCE(fr__company_totals.raised_usd_m [where depth=F], ipo__profile.capital_raised_usd_m, ma__deals.capital_raised_usd_m)"),
        "private_capital_src": ("Source column selected for private_capital_usd_m", "pipeline ownership rule"),
        "private_capital_fr_usd_m": ("Total private capital raised from Funding Rounds export (US$m)", "raw.fr__company_totals.raised_usd_m"),
        "private_capital_ipo_usd_m": ("Total private capital raised from IPO profile (US$m)", "raw.ipo__profile.capital_raised_usd_m"),
        "private_capital_ma_usd_m": ("Total private capital raised from M&A deals (US$m)", "raw.ma__deals.capital_raised_usd_m"),
        "private_capital_conflict_gt20pct": ("TRUE if any pair of non-null positive private capital sources differs by >20%", "ABS(a-b)/GREATEST(a,b) > 0.20"),
        "primary_exit_ref": ("Earliest exit event key (listing_id or deal_id) for the company", "MIN(exit_date) across ipo__listings and ma__deals"),
        "primary_exit_type": ("Type of primary exit (listing or deal)", "derived from primary_exit_ref"),
        "primary_exit_date": ("Date of primary exit (listing_date or COALESCE(closed_date, announced_date))", "ipo__listings / ma__deals"),
        "n_listings": ("Count of listing events for this company in ipo__listings", "COUNT(raw.ipo__listings)"),
        "n_deals": ("Count of private acquisition events for this company in ma__deals", "COUNT(raw.ma__deals)"),
        "in_ipo": ("TRUE if company_id appears in ipo__listings", "raw.ipo__listings"),
        "in_post": ("TRUE if company_id appears in post__listings_ref", "raw.post__listings_ref"),
        "in_ma": ("TRUE if company_id appears in ma__deals", "raw.ma__deals"),
        "in_fr": ("TRUE if company_id appears in fr__companies", "raw.fr__companies"),
        "in_vc": ("TRUE if company_id appears in vc__companies", "raw.vc__companies"),
        "computed_s_from_px_f": ("Computed stock multiple from quoted price, split factor, and offer price", "(quoted_price_usd * split_factor_f) / COALESCE(ipo__terms.offer_price_usd, post__listings_ref.offer_used_usd)"),
        "computed_value_vs_qqq": ("Computed stock multiple relative to Nasdaq-100 (QQQ) multiple", "stock_multiple_s / qqq_multiple_q"),
        "computed_alpha_pts": ("Computed excess return in multiple points (x100) vs Nasdaq-100", "(stock_multiple_s - qqq_multiple_q) * 100"),
        "computed_years_listed": ("Computed years elapsed from listing_date to horizon_date", "DATEDIFF('day', listing_date, horizon_date) / 365.25"),
        "computed_annualised_vs_qqq": ("Computed annualised outperformance vs Nasdaq-100", "(stock_multiple_s / qqq_multiple_q)^(1 / computed_years_listed) - 1"),
        "computed_market_value_usd_m": ("Computed implied market value (US$m) holding share count constant at listing level; understates value where shares were issued later", "core.listings.equity_value_usd_m * stock_multiple_s"),
        "computed_pre_money_usd_m": ("Computed pre-money valuation (US$m) where post_money >= amount", "post_money_usd_m - amount_usd_m"),
        "price_as_issued_usd": ("Price per share as issued (US$), populated only where price_basis = 'i'", "raw.fr__rounds.price_per_share_usd [price_basis='i']"),
        "price_ipo_basis_usd": ("Price per share on IPO share basis (US$), populated only where price_basis = 'x'", "raw.fr__rounds.price_per_share_usd [price_basis='x']"),
        "last_private": ("TRUE for the latest private round strictly prior to primary_exit_date per company", "computed per company_id from core.rounds"),
        "value_basis": ("Classification of position value: filed, modelled, pilot, or computed_hold (never mixed unlabelled)", "derived from proceeds_usd_m, proceeds_basis, vc_set, pilot_id, stake_after_pct"),
        "computed_hold_exit_usd_m": ("Computed holding value at exit (US$m) ONLY where proceeds_usd_m is blank and stake_after_pct exists; assumes nothing sold", "(stake_pct / 100) * equity_value_usd_m"),
        "computed_hold_y2_usd_m": ("Computed holding value at 2-year horizon (US$m) ONLY where proceeds_usd_m is blank; assumes nothing sold", "(stake_pct / 100) * equity_value_usd_m * post_ipo[y2].stock_multiple_s"),
        "computed_hold_end_usd_m": ("Computed holding value at data date / exit (US$m) ONLY where proceeds_usd_m is blank; assumes nothing sold", "(stake_pct / 100) * equity_value_usd_m * post_ipo[end].stock_multiple_s"),
        "computed_return_on_entry_x": ("Computed return multiple on entry (offer/entry_price on IPO basis, else equity_value/round post_money)", "offer_price_usd / entry_price_ipo_basis_usd OR equity_value_usd_m / entry_post_money_usd_m"),
        "computed_return_basis": ("Basis of computed_return_on_entry_x: price_ipo_basis or valuation (valuation overstates by later dilution)", "computed formula indicator"),
        "computed_ipo_vs_last_private_x": ("Computed IPO equity value divided by last private post-money valuation", "equity_value_usd_m / last_private_post_money_usd_m"),
        "computed_ipo_value_per_private_dollar": ("Computed IPO equity value divided by total private capital raised", "equity_value_usd_m / private_capital_usd_m"),
        "entry_basis": ("Provenance of entry_round/entry_date (fr_first_round when derived from first round in core.round_investors)", "core.round_investors + core.rounds"),
        "stake_before_pct": ("Holder stake (%) before offering (populated where stake_basis='b')", "raw.vc__relationships.stake_pct [stake_basis='b']"),
        "stake_after_pct": ("Holder stake (%) after offering / at listing / M&A closing (populated where stake_basis IN ('a','l','c'))", "raw.vc__relationships.stake_pct [stake_basis IN ('a','l','c')]"),
        "round_id": ("Composite primary key for round: company_id || '::' || round_key", "raw.fr__rounds.(company_id, round_key)"),
        "round_investor_id": ("Deterministic primary key for round investor row: company_id || '::' || round_key || '::' || _row_no", "raw.fr__round_investors"),
        "is_lead": ("TRUE if role in ('L','C'), FALSE if role='P', blank otherwise", "raw.fr__round_investors.role"),
    }

    objects = [
        ("core", "companies"), ("core", "rounds"), ("core", "round_investors"),
        ("core", "listings"), ("core", "post_ipo"), ("core", "deals"),
        ("core", "firms"), ("core", "funds"), ("core", "positions"),
        ("views", "company_panel"), ("views", "position_panel"), ("views", "benchmark_series"),
    ]

    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["t", "c", "def", "src"])
        for schema, tbl in objects:
            cols = con.execute(f'DESCRIBE "{schema}"."{tbl}"').fetchall()
            for col_info in cols:
                c = col_info[0]
                if c in explicit:
                    d_txt, s_txt = explicit[c]
                elif c.endswith("_label"):
                    base_c = c[:-6]
                    d_txt = f"Readable label for code column {base_c}"
                    s_txt = f"code lookup from export dictionary ({base_c})"
                elif c in raw_defs:
                    d_txt, s_txt = raw_defs[c]
                else:
                    d_txt = f"Column {c} in {schema}.{tbl}"
                    s_txt = f"{schema}.{tbl}"
                w.writerow([f"{schema}.{tbl}", c, d_txt, s_txt])


def _write_readme(con: duckdb.DuckDBPyConnection, path: str, raw_summary: dict[str, Any], counts: dict[str, int], version_diff: dict[str, Any] | None = None) -> None:
    lines = [
        f"# Five-Export Investment-Performance Database (Build {BUILD_DATE})",
        "",
        "## Export Versions & Dates",
        "",
        "| Prefix | Export | Version | Build Date | As-Of / Data Date |",
        "|---|---|---|---|---|",
    ]
    for p, info in sorted(raw_summary["exports"].items()):
        lines.append(f"| `{p}` | {info['name']} | {info['version']} | {info['build_date']} | {info['as_of']} |")

    lines += [
        "",
        "## Cross-Export Timing Note (Section 8.A.5)",
        "",
        f"- Active export cycle: ipo v{raw_summary['exports']['ipo']['version']} ({raw_summary['exports']['ipo']['as_of']}), post v{raw_summary['exports']['post']['version']} (built {raw_summary['exports']['post']['build_date']}, data date {raw_summary['exports']['post']['as_of']}), fr v{raw_summary['exports']['fr']['version']} ({raw_summary['exports']['fr']['as_of']}), vc v{raw_summary['exports']['vc']['version']} ({raw_summary['exports']['vc']['as_of']}), ma v{raw_summary['exports']['ma']['version']} ({raw_summary['exports']['ma']['as_of']}).",
        f"- Unmatched post__listings_ref listings absent from active ipo__listings: {con.execute('''SELECT COUNT(DISTINCT missing_parent_key) FROM ops.orphans WHERE child_table = 'core.post_ipo' ''').fetchone()[0]} listing_ids (preserved in core.post_ipo and logged in orphans.csv). Prior versions retained verbatim in raw without overwriting: " + ", ".join(f"{p} v{v['version']}" for p, vs in sorted(raw_summary.get("all_versions", {}).items()) for v in vs[:-1]) + ".",
        "",
        "## Folder & Script Note",
        "",
        "- Per workspace durability rules (folders named `build/` under `/workspace` are wiped on box updates), all pipeline scripts live in `/workspace/investment_db/pipeline/` (`01_load_raw.py` ... `09_checks.py` plus `run_all.py`). Untouched copies of the five raw export zips live in `/workspace/investment_db/raw_exports/`.",
        "",
        "## Table & View Row Counts",
        "",
        "| Output File | Rows |",
        "|---|---:|",
    ]
    for fname, cnt in counts.items():
        lines.append(f"| `{fname}` | {cnt:,} |")

    lines += [
        "",
        "## Dictionary Overrides vs. Prompt",
        "",
        "- **`vc__relationships` primary key:** The actual export uses `rel_id` (`R`+5 digits, 6,137 unique rows) rather than `(firm_id, fund_id, exit_ref)`, which has 22 duplicate tuples (52 rows) due to `exit_ref = '-'` (placeholder across distinct companies) and blank `fund_id` with distinct `vehicle` entities. `core.positions` uses `rel_id` as its PK so zero rows are dropped.",
        "- **`vc__funds` & `vc__funds_size_group` already in VC export:** VC v2.7 ships `vc__funds.csv` (763 funds with `vintage`, `committed_usd_m`, `strategy`, `src`) and `vc__funds_size_group.csv` (480 rows), directly populating `core.funds`.",
        "- **`fr__coverage` vs `fr__company_totals.depth`:** `fr__coverage` is a 6-row era summary table; per-company completeness (`depth = 'F'`) lives on `fr__companies.depth` and `fr__company_totals.depth`.",
        "- **Additional derived tables in exports:** `ipo__derived_listing` (4,472), `post__benchmarks` (371), `fr__company_totals` (2,785), `fr__entries` (18,516), `fr__implied_post_money` (5,103) are present as derived CSVs alongside base manifest tables.",
        "- **Post-IPO horizons (`k`):** Actual values in `post__px`/`post__returns` are `end`, `y2`, `l` (latest close for listings <2y old), and `d1` (first-day close).",
        "- **Position values (`vc__relationships`):** Value column is `proceeds_usd_m` with `proceeds_basis` codes (`rs`, `pv`, `sv`, `se`, `sg`, `sx`, `rp`, `dm`). `fund_id = '-'` denotes a firm-level total kept beside fund rows (excluded from stake sums and never added to fund rows).",
        "- **Hand-off outbox files ignored as data:** All `*_outbox_*.csv` files across the five exports were skipped during raw data load and logged in `build_log.md`.",
        "",
        "## Standing Caveats (Section 10)",
        "",
        "- **Failures without final price:** 156 of 450 bankrupt/liquidated/delisted (`B`/`L`/`D`) listings in `post__outcomes` have no `end` price. They remain `NULL` (never set to 0).",
        "- **Holder lists are partial:** Firm and fund roll-ups are floors.",
        "- **Blank funds & missing entry dates:** 4,451 of 6,137 positions have blank `fund_id` (plus 10 with `-`). Blank funds are never assigned to a firm's nearest vintage.",
        "- **M&A thin below $100m & modelled values:** Acquisition values below $100m are sparse and many M&A holder values are modelled (`pv`/`sv`/`se`/`sg`). Always split roll-ups by `value_basis` and `conf`.",
        "- **`computed_market_value_usd_m`:** Holds share count constant at the listing level (`equity_value_usd_m * s`) and understates current market value where shares were issued after listing.",
        "- **`computed_hold_*`:** Assumes nothing was sold since listing; computed only where `proceeds_usd_m` is blank and post-offering stake exists.",
    ]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def _write_release_log(con: duckdb.DuckDBPyConnection, path: str, raw_summary: dict[str, Any], counts: dict[str, int], version_diff: dict[str, Any] | None = None) -> None:
    top50 = con.execute("""
        SELECT priority_tier, gap_category, entity_key, company_name, sector_group, exit_value_usd_m, detail
        FROM ops.gaps
        ORDER BY priority_tier ASC, exit_value_usd_m DESC NULLS LAST, gap_category, entity_key
        LIMIT 50
    """).fetchall()

    gap_summary = con.execute("""
        SELECT priority_tier, gap_category, COUNT(*) AS n_items,
               ROUND(SUM(COALESCE(exit_value_usd_m, 0)), 1) AS total_exit_val_m
        FROM ops.gaps
        GROUP BY priority_tier, gap_category
        ORDER BY priority_tier, n_items DESC
    """).fetchall()

    lines = [
        f"# Release Log — {BUILD_DATE} (Initial Baseline Release)",
        "",
        "## What Changed Since Last Release",
        "",
        f"- Active export versions: " + ", ".join(f"{p} v{info['version']}" for p, info in sorted(raw_summary["exports"].items())) + ".",
        f"- Core tables assembled: {counts['companies.csv']:,} companies, {counts['listings.csv']:,} listings, {counts['post_ipo.csv']:,} post-IPO horizon rows, {counts['deals.csv']:,} M&A deals, {counts['rounds.csv']:,} private rounds, {counts['round_investors.csv']:,} round-investor rows, {counts['firms.csv']:,} firms, {counts['funds.csv']:,} funds, {counts['positions.csv']:,} positions.",
        f"- Logged {counts['conflicts.csv']:,} conflicts, {counts['orphans.csv']:,} orphan rows, and {counts['gaps.csv']:,} gap queue items. Zero overrides or external supplements applied in this baseline build.",
        "",
    ]

    if version_diff and version_diff.get("upgrades"):
        for up in version_diff["upgrades"]:
            lines += [
                "",
                f"## Export Upgrade Diff: {up['prefix']} v{up['old_version']} ({up['old_as_of']}) -> v{up['new_version']} ({up['new_as_of']})",
                "",
                "| Table | Old Rows | New Rows | Added | Removed | Changed Rows | Material Overwrites | Unexplained | Added Columns |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---|",
            ]
            for t in up["tables"]:
                lines.append(
                    f"| {t['table']} | {t['old_rows']:,} | {t['new_rows']:,} | {t['added']:,} | {t['removed']:,} | {t['changed']:,} | {t['material_overwrites']:,} | {t['unexplained']:,} | {', '.join(t['added_cols'])} |"
                )
            lines += ["", "### Material Non-Blank Value Overwrites & Stated Reasons", ""]
            for mc in up["material_changes"]:
                lines.append(f"- {mc['table']} {mc['key']}.{mc['field']}: {mc['old']} -> {mc['new']} (explained={mc['explained']}; {mc['reason']})")

    lines += [
        "",
        "## Gap Summary by Priority Tier",
        "",
        "| Tier | Gap Category | Items | Sum Exit Value at Stake ($m) |",
        "|---:|---|---:|---:|",
    ]
    for tier, cat, n, tot in gap_summary:
        lines.append(f"| {tier} | `{cat}` | {n:,} | {tot:,.1f} |")

    lines += [
        "",
        "## Top 50 Priority-Queue Items for Next Research Cycle (Ranked by Tier & Exit Value at Stake)",
        "",
        "| Rank | Tier | Category | Key | Company | Sector | Exit Value ($m) | Detail |",
        "|---:|---:|---|---|---|---|---:|---|",
    ]
    for idx, (tier, cat, key, cname, sec, val, det) in enumerate(top50, start=1):
        val_s = f"{val:,.1f}" if val is not None else ""
        lines.append(f"| {idx} | {tier} | `{cat}` | `{key}` | {cname or ''} | {sec or ''} | {val_s} | {det or ''} |")

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
