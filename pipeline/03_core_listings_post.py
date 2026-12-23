"""Step 03: Build core.listings and core.post_ipo."""
from __future__ import annotations

import duckdb

from common import (
    BACKING_LABELS,
    DATE_BASIS_LABELS,
    HORIZON_LABELS,
    OUTCOME_LABELS,
    PX_BASIS_LABELS,
    ROUTE_LABELS,
    sql_case_map,
)


def build_listings(con: duckdb.DuckDBPyConnection) -> int:
    con.execute("DROP TABLE IF EXISTS core.listings;")
    con.execute("""
        CREATE TABLE core.listings (
            listing_id VARCHAR PRIMARY KEY,
            company_id VARCHAR,
            name VARCHAR,
            ticker VARCHAR,
            exchange VARCHAR,
            listing_date VARCHAR,
            date_basis VARCHAR,
            date_basis_label VARCHAR,
            priced_date VARCHAR,
            route VARCHAR,
            route_label VARCHAR,
            backing VARCHAR,
            backing_label VARCHAR,
            vc_basis VARCHAR,
            depth VARCHAR,
            cik VARCHAR,
            us_investor VARCHAR,
            offer_price_usd DOUBLE,
            price_basis VARCHAR,
            shares_offered_m DOUBLE,
            option_shares_m DOUBLE,
            shares_out_m DOUBLE,
            shares_out_unit VARCHAR,
            secondary_shares_m DOUBLE,
            gross_proceeds_usd_m DOUBLE,
            equity_value_usd_m DOUBLE,
            lockup_days INTEGER,
            lockup_release VARCHAR,
            underwriters VARCHAR,
            dual_class VARCHAR,
            ads_ratio DOUBLE,
            prospectus_ref VARCHAR,
            prospectus_form VARCHAR,
            founded_year INTEGER,
            age_at_listing DOUBLE,
            sector_group VARCHAR,
            sector_detail VARCHAR,
            hq_country VARCHAR,
            hq_state VARCHAR,
            hq_city VARCHAR,
            capital_raised_usd_m DOUBLE,
            ttm_revenue_usd_m DOUBLE,
            sic VARCHAR,
            cusip VARCHAR,
            spac_name VARCHAR,
            spac_close_date VARCHAR,
            spac_pipe_usd_m DOUBLE,
            spac_pipe_shares_m DOUBLE,
            spac_redeemed_shares_m DOUBLE,
            spac_ticker VARCHAR,
            spac_cik VARCHAR,
            outcome VARCHAR,
            outcome_label VARCHAR,
            end_date VARCHAR,
            counterparty VARCHAR,
            consideration VARCHAR,
            cash_per_unit_usd DOUBLE,
            stock_ratio DOUBLE,
            counterparty_close_usd DOUBLE,
            other_per_unit_usd DOUBLE,
            counterparty_ticker VARCHAR,
            src_grade VARCHAR,
            gap VARCHAR,
            note VARCHAR,
            src_export VARCHAR,
            src_version VARCHAR,
            src_table VARCHAR,
            src_key VARCHAR
        );
    """)

    route_case = sql_case_map("NULLIF(TRIM(l.route), '')", ROUTE_LABELS)
    backing_case = sql_case_map("NULLIF(TRIM(l.backing), '')", BACKING_LABELS)
    date_basis_case = sql_case_map("NULLIF(TRIM(l.date_basis), '')", DATE_BASIS_LABELS)
    outcome_case = sql_case_map("NULLIF(TRIM(o.outcome), '')", OUTCOME_LABELS)

    con.execute(f"""
        INSERT INTO core.listings
        SELECT
            l.listing_id,
            NULLIF(TRIM(l.company_id), '') AS company_id,
            NULLIF(TRIM(l.name), '') AS name,
            NULLIF(TRIM(l.ticker), '') AS ticker,
            NULLIF(TRIM(t.exchange), '') AS exchange,
            NULLIF(TRIM(l.listing_date), '') AS listing_date,
            NULLIF(TRIM(l.date_basis), '') AS date_basis,
            {date_basis_case} AS date_basis_label,
            NULLIF(TRIM(l.priced_date), '') AS priced_date,
            NULLIF(TRIM(l.route), '') AS route,
            {route_case} AS route_label,
            NULLIF(TRIM(l.backing), '') AS backing,
            {backing_case} AS backing_label,
            NULLIF(TRIM(l.vc_basis), '') AS vc_basis,
            NULLIF(TRIM(l.depth), '') AS depth,
            NULLIF(TRIM(l.cik), '') AS cik,
            NULLIF(TRIM(l.us_investor), '') AS us_investor,
            TRY_CAST(NULLIF(TRIM(t.offer_price_usd), '') AS DOUBLE) AS offer_price_usd,
            NULLIF(TRIM(t.price_basis), '') AS price_basis,
            TRY_CAST(NULLIF(TRIM(t.shares_offered_m), '') AS DOUBLE) AS shares_offered_m,
            TRY_CAST(NULLIF(TRIM(t.option_shares_m), '') AS DOUBLE) AS option_shares_m,
            TRY_CAST(NULLIF(TRIM(t.shares_out_m), '') AS DOUBLE) AS shares_out_m,
            NULLIF(TRIM(t.shares_out_unit), '') AS shares_out_unit,
            TRY_CAST(NULLIF(TRIM(t.secondary_shares_m), '') AS DOUBLE) AS secondary_shares_m,
            TRY_CAST(NULLIF(TRIM(dl.gross_proceeds_usd_m), '') AS DOUBLE) AS gross_proceeds_usd_m,
            TRY_CAST(NULLIF(TRIM(dl.equity_value_usd_m), '') AS DOUBLE) AS equity_value_usd_m,
            TRY_CAST(NULLIF(TRIM(t.lockup_days), '') AS INTEGER) AS lockup_days,
            NULLIF(TRIM(t.lockup_release), '') AS lockup_release,
            NULLIF(TRIM(t.underwriters), '') AS underwriters,
            NULLIF(TRIM(t.dual_class), '') AS dual_class,
            TRY_CAST(NULLIF(TRIM(t.ads_ratio), '') AS DOUBLE) AS ads_ratio,
            NULLIF(TRIM(t.prospectus_ref), '') AS prospectus_ref,
            NULLIF(TRIM(t.prospectus_form), '') AS prospectus_form,
            TRY_CAST(NULLIF(TRIM(l.founded_year), '') AS INTEGER) AS founded_year,
            TRY_CAST(NULLIF(TRIM(dl.age_at_listing), '') AS DOUBLE) AS age_at_listing,
            COALESCE(NULLIF(TRIM(p.sector_group), ''), NULLIF(TRIM(dl.sector_group), '')) AS sector_group,
            NULLIF(TRIM(p.sector_detail), '') AS sector_detail,
            NULLIF(TRIM(p.hq_country), '') AS hq_country,
            NULLIF(TRIM(p.hq_state), '') AS hq_state,
            NULLIF(TRIM(p.hq_city), '') AS hq_city,
            TRY_CAST(NULLIF(TRIM(p.capital_raised_usd_m), '') AS DOUBLE) AS capital_raised_usd_m,
            TRY_CAST(NULLIF(TRIM(p.ttm_revenue_usd_m), '') AS DOUBLE) AS ttm_revenue_usd_m,
            NULLIF(TRIM(p.sic), '') AS sic,
            NULLIF(TRIM(p.cusip), '') AS cusip,
            NULLIF(TRIM(sp.spac_name), '') AS spac_name,
            NULLIF(TRIM(sp.close_date), '') AS spac_close_date,
            TRY_CAST(NULLIF(TRIM(sp.pipe_usd_m), '') AS DOUBLE) AS spac_pipe_usd_m,
            TRY_CAST(NULLIF(TRIM(sp.pipe_shares_m), '') AS DOUBLE) AS spac_pipe_shares_m,
            TRY_CAST(NULLIF(TRIM(sp.redeemed_shares_m), '') AS DOUBLE) AS spac_redeemed_shares_m,
            NULLIF(TRIM(sp.spac_ticker), '') AS spac_ticker,
            NULLIF(TRIM(sp.spac_cik), '') AS spac_cik,
            NULLIF(TRIM(o.outcome), '') AS outcome,
            {outcome_case} AS outcome_label,
            NULLIF(TRIM(o.end_date), '') AS end_date,
            NULLIF(TRIM(o.counterparty), '') AS counterparty,
            NULLIF(TRIM(o.consideration), '') AS consideration,
            TRY_CAST(NULLIF(TRIM(o.cash_per_unit_usd), '') AS DOUBLE) AS cash_per_unit_usd,
            TRY_CAST(NULLIF(TRIM(o.stock_ratio), '') AS DOUBLE) AS stock_ratio,
            TRY_CAST(NULLIF(TRIM(o.counterparty_close_usd), '') AS DOUBLE) AS counterparty_close_usd,
            TRY_CAST(NULLIF(TRIM(o.other_per_unit_usd), '') AS DOUBLE) AS other_per_unit_usd,
            NULLIF(TRIM(o.counterparty_ticker), '') AS counterparty_ticker,
            NULLIF(TRIM(l.src_grade), '') AS src_grade,
            NULLIF(TRIM(l.gap), '') AS gap,
            NULLIF(TRIM(l.note), '') AS note,
            'ipo' AS src_export,
            l._export_version AS src_version,
            'ipo__listings' AS src_table,
            l.listing_id AS src_key
        FROM raw.ipo__listings l
        LEFT JOIN raw.ipo__terms t ON l.listing_id = t.listing_id
        LEFT JOIN raw.ipo__derived_listing dl ON l.listing_id = dl.listing_id
        LEFT JOIN raw.ipo__profile p ON l.listing_id = p.listing_id
        LEFT JOIN raw.ipo__spac_terms sp ON l.listing_id = sp.listing_id
        LEFT JOIN raw.post__outcomes o ON l.listing_id = o.listing_id
        ORDER BY l.listing_id;
    """)

    return con.execute("SELECT COUNT(*) FROM core.listings").fetchone()[0]


def build_post_ipo(con: duckdb.DuckDBPyConnection) -> int:
    con.execute("DROP TABLE IF EXISTS core.post_ipo;")
    con.execute("""
        CREATE TABLE core.post_ipo (
            listing_id VARCHAR NOT NULL,
            horizon_code VARCHAR NOT NULL,
            horizon_label VARCHAR,
            horizon_date VARCHAR,
            px_date VARCHAR,
            quoted_price_usd DOUBLE,
            split_factor_f DOUBLE,
            price_basis VARCHAR,
            price_basis_label VARCHAR,
            offer_used_usd DOUBLE,
            stock_multiple_s DOUBLE,
            qqq_multiple_q DOUBLE,
            computed_s_from_px_f DOUBLE,
            computed_value_vs_qqq DOUBLE,
            computed_alpha_pts DOUBLE,
            computed_years_listed DOUBLE,
            computed_annualised_vs_qqq DOUBLE,
            computed_market_value_usd_m DOUBLE,
            src_export VARCHAR,
            src_version VARCHAR,
            src_table VARCHAR,
            src_key VARCHAR,
            PRIMARY KEY (listing_id, horizon_code)
        );
    """)

    h_case = sql_case_map("COALESCE(NULLIF(TRIM(px.k), ''), NULLIF(TRIM(r.k), ''))", HORIZON_LABELS)
    b_case = sql_case_map("NULLIF(TRIM(px.b), '')", PX_BASIS_LABELS)

    con.execute(f"""
        WITH base AS (
            SELECT
                COALESCE(px.listing_id, r.listing_id) AS listing_id,
                COALESCE(NULLIF(TRIM(px.k), ''), NULLIF(TRIM(r.k), '')) AS horizon_code,
                {h_case} AS horizon_label,
                NULLIF(TRIM(r.date), '') AS horizon_date,
                NULLIF(TRIM(px.px_date), '') AS px_date,
                TRY_CAST(NULLIF(TRIM(px.px), '') AS DOUBLE) AS quoted_price_usd,
                TRY_CAST(NULLIF(TRIM(px.f), '') AS DOUBLE) AS split_factor_f,
                NULLIF(TRIM(px.b), '') AS price_basis,
                {b_case} AS price_basis_label,
                TRY_CAST(NULLIF(TRIM(ref.offer_used_usd), '') AS DOUBLE) AS offer_used_usd,
                TRY_CAST(NULLIF(TRIM(r.s), '') AS DOUBLE) AS stock_multiple_s,
                TRY_CAST(NULLIF(TRIM(r.q), '') AS DOUBLE) AS qqq_multiple_q,
                l.offer_price_usd AS ipo_offer_price_usd,
                l.equity_value_usd_m AS ipo_equity_value_usd_m,
                COALESCE(l.listing_date, NULLIF(TRIM(ref.listing_date), '')) AS eff_listing_date,
                COALESCE(px._export_version, r._export_version) AS _export_version
            FROM raw.post__px px
            FULL OUTER JOIN raw.post__returns r
                ON px.listing_id = r.listing_id AND px.k = r.k
            LEFT JOIN raw.post__listings_ref ref
                ON COALESCE(px.listing_id, r.listing_id) = ref.listing_id
            LEFT JOIN core.listings l
                ON COALESCE(px.listing_id, r.listing_id) = l.listing_id
        ),
        calc AS (
            SELECT
                *,
                COALESCE(ipo_offer_price_usd, offer_used_usd) AS eff_offer_usd,
                CASE
                    WHEN TRY_CAST(horizon_date AS DATE) IS NOT NULL
                     AND TRY_CAST(eff_listing_date AS DATE) IS NOT NULL
                     AND DATEDIFF('day', TRY_CAST(eff_listing_date AS DATE), TRY_CAST(horizon_date AS DATE)) > 0
                    THEN DATEDIFF('day', TRY_CAST(eff_listing_date AS DATE), TRY_CAST(horizon_date AS DATE)) / 365.25
                    ELSE NULL
                END AS yrs
            FROM base
        )
        INSERT INTO core.post_ipo
        SELECT
            listing_id,
            horizon_code,
            horizon_label,
            horizon_date,
            px_date,
            quoted_price_usd,
            split_factor_f,
            price_basis,
            price_basis_label,
            offer_used_usd,
            stock_multiple_s,
            qqq_multiple_q,
            CASE
                WHEN quoted_price_usd IS NOT NULL AND split_factor_f IS NOT NULL AND eff_offer_usd IS NOT NULL AND eff_offer_usd > 0
                THEN (quoted_price_usd * split_factor_f) / eff_offer_usd
                ELSE NULL
            END AS computed_s_from_px_f,
            CASE
                WHEN stock_multiple_s IS NOT NULL AND qqq_multiple_q IS NOT NULL AND qqq_multiple_q > 0
                THEN ROUND(stock_multiple_s / qqq_multiple_q, 6)
                ELSE NULL
            END AS computed_value_vs_qqq,
            CASE
                WHEN stock_multiple_s IS NOT NULL AND qqq_multiple_q IS NOT NULL
                THEN ROUND((stock_multiple_s - qqq_multiple_q) * 100.0, 4)
                ELSE NULL
            END AS computed_alpha_pts,
            ROUND(yrs, 4) AS computed_years_listed,
            CASE
                WHEN stock_multiple_s IS NOT NULL AND stock_multiple_s > 0
                 AND qqq_multiple_q IS NOT NULL AND qqq_multiple_q > 0
                 AND yrs IS NOT NULL AND yrs > 0
                THEN ROUND(POW(stock_multiple_s / qqq_multiple_q, 1.0 / yrs) - 1.0, 6)
                ELSE NULL
            END AS computed_annualised_vs_qqq,
            CASE
                WHEN ipo_equity_value_usd_m IS NOT NULL AND stock_multiple_s IS NOT NULL
                THEN ROUND(ipo_equity_value_usd_m * stock_multiple_s, 4)
                ELSE NULL
            END AS computed_market_value_usd_m,
            'post' AS src_export,
            _export_version AS src_version,
            'post__px+post__returns' AS src_table,
            listing_id || '::' || horizon_code AS src_key
        FROM calc
        ORDER BY listing_id, horizon_code;
    """)

    return con.execute("SELECT COUNT(*) FROM core.post_ipo").fetchone()[0]
