"""Step 07: Build read-only analytical views (views.company_panel, views.position_panel) from core only."""
from __future__ import annotations

import duckdb


def build_views(con: duckdb.DuckDBPyConnection) -> tuple[int, int]:
    con.execute("DROP VIEW IF EXISTS views.company_panel;")
    con.execute("""
        CREATE VIEW views.company_panel AS
        WITH round_agg AS (
            SELECT
                company_id,
                COUNT(*) AS n_rounds,
                MIN(close_date) AS first_round_date,
                MAX(close_date) AS last_round_date
            FROM core.rounds
            GROUP BY company_id
        ),
        last_priv AS (
            SELECT
                company_id,
                round_key AS last_private_round_key,
                close_date AS last_private_date,
                series AS last_private_series,
                amount_usd_m AS last_private_amount_usd_m,
                COALESCE(post_money_usd_m, implied_post_money_usd_m) AS last_private_post_money_usd_m,
                CASE
                    WHEN post_money_usd_m IS NOT NULL THEN 'rounds.post_money_usd_m'
                    WHEN implied_post_money_usd_m IS NOT NULL THEN 'implied_post_money_usd_m'
                    ELSE NULL
                END AS last_private_post_money_src
            FROM core.rounds
            WHERE last_private = TRUE
        ),
        holder_agg AS (
            SELECT
                company_id,
                COUNT(*) AS n_positions,
                COUNT(DISTINCT firm_id) AS n_distinct_firms
            FROM core.positions
            WHERE company_id IS NOT NULL
            GROUP BY company_id
        ),
        post_y2 AS (
            SELECT
                listing_id,
                horizon_date AS y2_date,
                stock_multiple_s AS y2_s,
                qqq_multiple_q AS y2_q,
                computed_value_vs_qqq AS y2_value_vs_qqq,
                computed_alpha_pts AS y2_alpha_pts,
                computed_market_value_usd_m AS y2_market_value_usd_m
            FROM core.post_ipo
            WHERE horizon_code = 'y2'
        ),
        post_end AS (
            SELECT
                listing_id,
                horizon_date AS end_horizon_date,
                stock_multiple_s AS end_s,
                qqq_multiple_q AS end_q,
                computed_value_vs_qqq AS end_value_vs_qqq,
                computed_alpha_pts AS end_alpha_pts,
                computed_annualised_vs_qqq AS end_annualised_vs_qqq,
                computed_market_value_usd_m AS end_market_value_usd_m
            FROM core.post_ipo
            WHERE horizon_code = 'end'
        )
        SELECT
            c.company_id,
            c.name,
            c.sector_group,
            c.sector_detail,
            c.hq_country,
            c.hq_state,
            c.founded_year,
            c.status,
            c.primary_exit_ref,
            c.primary_exit_type,
            c.primary_exit_date,
            c.n_listings,
            c.n_deals,
            c.in_ipo,
            c.in_post,
            c.in_ma,
            c.in_fr,
            c.in_vc,
            c.fr_depth,
            c.private_capital_usd_m,
            c.private_capital_src,
            c.private_capital_fr_usd_m,
            c.private_capital_ipo_usd_m,
            c.private_capital_ma_usd_m,
            c.private_capital_conflict_gt20pct,
            ra.n_rounds,
            ra.first_round_date,
            ra.last_round_date,
            lp.last_private_round_key,
            lp.last_private_date,
            lp.last_private_series,
            lp.last_private_amount_usd_m,
            lp.last_private_post_money_usd_m,
            lp.last_private_post_money_src,
            l.ticker AS listing_ticker,
            l.exchange AS listing_exchange,
            l.route AS listing_route,
            l.route_label AS listing_route_label,
            l.backing AS listing_backing,
            l.offer_price_usd,
            l.gross_proceeds_usd_m,
            l.equity_value_usd_m,
            l.outcome AS listing_outcome,
            l.outcome_label AS listing_outcome_label,
            l.end_date AS listing_end_date,
            l.counterparty AS listing_counterparty,
            py2.y2_date,
            py2.y2_s,
            py2.y2_q,
            py2.y2_value_vs_qqq,
            py2.y2_alpha_pts,
            py2.y2_market_value_usd_m,
            pend.end_horizon_date,
            pend.end_s,
            pend.end_q,
            pend.end_value_vs_qqq,
            pend.end_alpha_pts,
            pend.end_annualised_vs_qqq,
            pend.end_market_value_usd_m,
            d.acquirer AS deal_acquirer,
            d.status AS deal_status,
            d.value_usd_m AS deal_value_usd_m,
            d.value_scope AS deal_value_scope,
            COALESCE(l.equity_value_usd_m, d.value_usd_m) AS primary_exit_value_usd_m,
            CASE
                WHEN l.equity_value_usd_m IS NOT NULL AND lp.last_private_post_money_usd_m IS NOT NULL AND lp.last_private_post_money_usd_m > 0
                THEN ROUND(l.equity_value_usd_m / lp.last_private_post_money_usd_m, 4)
                ELSE NULL
            END AS computed_ipo_vs_last_private_x,
            CASE
                WHEN l.equity_value_usd_m IS NOT NULL AND c.private_capital_usd_m IS NOT NULL AND c.private_capital_usd_m > 0
                THEN ROUND(l.equity_value_usd_m / c.private_capital_usd_m, 4)
                ELSE NULL
            END AS computed_ipo_value_per_private_dollar,
            COALESCE(ha.n_positions, 0)::INTEGER AS n_positions,
            COALESCE(ha.n_distinct_firms, 0)::INTEGER AS n_distinct_firms
        FROM core.companies c
        LEFT JOIN round_agg ra ON c.company_id = ra.company_id
        LEFT JOIN last_priv lp ON c.company_id = lp.company_id
        LEFT JOIN core.listings l ON c.primary_exit_ref = l.listing_id
        LEFT JOIN core.deals d ON c.primary_exit_ref = d.deal_id
        LEFT JOIN post_y2 py2 ON c.primary_exit_ref = py2.listing_id
        LEFT JOIN post_end pend ON c.primary_exit_ref = pend.listing_id
        LEFT JOIN holder_agg ha ON c.company_id = ha.company_id
        ORDER BY c.company_id;
    """)

    con.execute("DROP VIEW IF EXISTS views.position_panel;")
    con.execute("""
        CREATE VIEW views.position_panel AS
        WITH post_y2 AS (
            SELECT listing_id, stock_multiple_s AS y2_s, qqq_multiple_q AS y2_q
            FROM core.post_ipo WHERE horizon_code = 'y2'
        ),
        post_end AS (
            SELECT listing_id, stock_multiple_s AS end_s, qqq_multiple_q AS end_q
            FROM core.post_ipo WHERE horizon_code = 'end'
        )
        SELECT
            p.rel_id,
            p.firm_id,
            fm.name AS firm_name,
            fm.holder_type,
            fm.type_detail,
            p.fund_id,
            fu.fund_name,
            fu.vintage AS fund_vintage,
            fu.committed_usd_m AS fund_committed_usd_m,
            fu.size_group AS fund_size_group,
            p.exit_ref,
            p.company_id,
            c.name AS company_name,
            c.sector_group,
            CASE
                WHEN l.listing_id IS NOT NULL THEN 'listing'
                WHEN d.deal_id IS NOT NULL THEN 'deal'
                ELSE NULL
            END AS exit_type,
            COALESCE(l.listing_date, d.closed_date, d.announced_date) AS exit_date,
            COALESCE(l.equity_value_usd_m, d.value_usd_m) AS exit_value_usd_m,
            p.entry_round,
            p.entry_date,
            p.entry_price_usd,
            p.entry_price_basis,
            p.entry_amount_usd_m,
            p.entry_basis,
            p.stake_pct,
            p.stake_basis,
            p.stake_basis_label,
            p.stake_before_pct,
            p.stake_after_pct,
            p.shares,
            p.proceeds_usd_m,
            p.proceeds_basis,
            p.value_basis,
            p.computed_hold_exit_usd_m,
            p.computed_hold_y2_usd_m,
            p.computed_hold_end_usd_m,
            p.computed_return_on_entry_x,
            p.computed_return_basis,
            py2.y2_s,
            py2.y2_q,
            pend.end_s,
            pend.end_q,
            p.conf,
            p.src_grade,
            p.holder_as_filed,
            p.evidence_ref,
            p.vc_set,
            p.vehicle,
            p.gap
        FROM core.positions p
        LEFT JOIN core.firms fm ON p.firm_id = fm.firm_id
        LEFT JOIN core.funds fu ON p.fund_id = fu.fund_id
        LEFT JOIN core.companies c ON p.company_id = c.company_id
        LEFT JOIN core.listings l ON p.exit_ref = l.listing_id
        LEFT JOIN core.deals d ON p.exit_ref = d.deal_id
        LEFT JOIN post_y2 py2 ON p.exit_ref = py2.listing_id
        LEFT JOIN post_end pend ON p.exit_ref = pend.listing_id
        ORDER BY p.rel_id;
    """)


    con.execute("DROP VIEW IF EXISTS views.benchmark_series;")
    con.execute("""
        CREATE VIEW views.benchmark_series AS
        WITH post_unpivot AS (
            SELECT 'QQQ' AS benchmark_code, date, TRY_CAST(NULLIF(TRIM(qqq), '') AS DOUBLE) AS close_value,
                   'post__benchmarks (v' || _export_version || ')' AS source, 'raw.post__benchmarks' AS src_table
            FROM raw.post__benchmarks WHERE NULLIF(TRIM(qqq), '') IS NOT NULL
            UNION ALL
            SELECT 'NDX' AS benchmark_code, date, TRY_CAST(NULLIF(TRIM(ndx), '') AS DOUBLE) AS close_value,
                   'post__benchmarks (v' || _export_version || ')' AS source, 'raw.post__benchmarks' AS src_table
            FROM raw.post__benchmarks WHERE NULLIF(TRIM(ndx), '') IS NOT NULL
            UNION ALL
            SELECT 'IWM' AS benchmark_code, date, TRY_CAST(NULLIF(TRIM(iwm), '') AS DOUBLE) AS close_value,
                   'post__benchmarks (v' || _export_version || ')' AS source, 'raw.post__benchmarks' AS src_table
            FROM raw.post__benchmarks WHERE NULLIF(TRIM(iwm), '') IS NOT NULL
            UNION ALL
            SELECT 'XBI' AS benchmark_code, date, TRY_CAST(NULLIF(TRIM(xbi), '') AS DOUBLE) AS close_value,
                   'post__benchmarks (v' || _export_version || ')' AS source, 'raw.post__benchmarks' AS src_table
            FROM raw.post__benchmarks WHERE NULLIF(TRIM(xbi), '') IS NOT NULL
        ),
        sup_bm AS (
            SELECT benchmark_code, date, value AS close_value, source, 'ops.supplements_benchmarks' AS src_table
            FROM ops.supplements_benchmarks
        )
        SELECT * FROM post_unpivot
        UNION ALL
        SELECT * FROM sup_bm
        ORDER BY benchmark_code, date;
    """)

    n_cp = con.execute("SELECT COUNT(*) FROM views.company_panel").fetchone()[0]
    n_pp = con.execute("SELECT COUNT(*) FROM views.position_panel").fetchone()[0]
    return n_cp, n_pp
