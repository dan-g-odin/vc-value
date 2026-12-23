"""Step 06: Build core.firms, core.funds, and core.positions."""
from __future__ import annotations

import duckdb

from common import STAKE_BASIS_LABELS, VC_SET_LABELS, sql_case_map


def build_vc(con: duckdb.DuckDBPyConnection) -> tuple[int, int, int]:
    # 1. core.firms
    con.execute("DROP TABLE IF EXISTS core.firms;")
    con.execute("""
        CREATE TABLE core.firms (
            firm_id VARCHAR PRIMARY KEY,
            name VARCHAR,
            holder_type VARCHAR,
            core_venture VARCHAR,
            parent_firm_id VARCHAR,
            type_detail VARCHAR,
            note VARCHAR,
            src_export VARCHAR,
            src_version VARCHAR,
            src_table VARCHAR,
            src_key VARCHAR
        );
    """)
    con.execute("""
        INSERT INTO core.firms
        SELECT
            firm_id,
            NULLIF(TRIM(name), '') AS name,
            NULLIF(TRIM(holder_type), '') AS holder_type,
            NULLIF(TRIM(core_venture), '') AS core_venture,
            NULLIF(TRIM(parent_firm_id), '') AS parent_firm_id,
            NULLIF(TRIM(type_detail), '') AS type_detail,
            NULLIF(TRIM(note), '') AS note,
            'vc' AS src_export,
            _export_version AS src_version,
            'vc__firms' AS src_table,
            firm_id AS src_key
        FROM raw.vc__firms
        UNION ALL
        SELECT
            sf.firm_id,
            sf.name,
            sf.holder_type,
            sf.core_venture,
            sf.parent_firm_id,
            sf.type_detail,
            sf.note,
            'supplement_edgar' AS src_export,
            sf.access_date AS src_version,
            'ops.supplements_firms' AS src_table,
            sf.firm_id AS src_key
        FROM ops.supplements_firms sf
        LEFT JOIN raw.vc__firms rf ON sf.firm_id = rf.firm_id
        WHERE rf.firm_id IS NULL
        ORDER BY firm_id;
    """)

    # 2. core.funds (vc__funds + Section 7 supplements from ops.supplements_funds; never overwrites populated export cells)
    con.execute("DROP TABLE IF EXISTS core.funds;")
    con.execute("""
        CREATE TABLE core.funds (
            fund_id VARCHAR PRIMARY KEY,
            firm_id VARCHAR,
            fund_name VARCHAR,
            vintage INTEGER,
            committed_usd_m DOUBLE,
            committed_src VARCHAR,
            size_group VARCHAR,
            strategy VARCHAR,
            strategy_src VARCHAR,
            source VARCHAR,
            src_export VARCHAR,
            src_version VARCHAR,
            src_table VARCHAR,
            src_key VARCHAR
        );
    """)
    con.execute("""
        WITH sup_pivot AS (
            SELECT
                fund_id,
                MAX(CASE WHEN field = 'firm_id' THEN value END) AS sup_firm_id,
                MAX(CASE WHEN field = 'fund_name' THEN value END) AS sup_fund_name,
                TRY_CAST(MAX(CASE WHEN field = 'vintage' THEN value END) AS INTEGER) AS sup_vintage,
                TRY_CAST(MAX(CASE WHEN field = 'committed_usd_m' THEN value END) AS DOUBLE) AS sup_committed,
                MAX(CASE WHEN field = 'strategy' THEN value END) AS sup_strategy,
                MAX(source) AS sup_source
            FROM ops.supplements_funds
            GROUP BY fund_id
        ),
        existing_funds AS (
            SELECT
                f.fund_id,
                NULLIF(TRIM(f.firm_id), '') AS firm_id,
                NULLIF(TRIM(f.label), '') AS fund_name,
                COALESCE(TRY_CAST(NULLIF(TRIM(f.vintage), '') AS INTEGER), sp.sup_vintage) AS vintage,
                COALESCE(TRY_CAST(NULLIF(TRIM(f.committed_usd_m), '') AS DOUBLE), sp.sup_committed) AS committed_usd_m,
                CASE
                    WHEN NULLIF(TRIM(f.committed_usd_m), '') IS NOT NULL THEN 'vc__funds.committed_usd_m'
                    WHEN sp.sup_committed IS NOT NULL THEN 'supplement_vc_value:fund_generations'
                    ELSE NULL
                END AS committed_src,
                COALESCE(
                    NULLIF(TRIM(sg.size_group), ''),
                    CASE
                        WHEN COALESCE(TRY_CAST(NULLIF(TRIM(f.committed_usd_m), '') AS DOUBLE), sp.sup_committed) IS NULL THEN NULL
                        WHEN COALESCE(TRY_CAST(NULLIF(TRIM(f.committed_usd_m), '') AS DOUBLE), sp.sup_committed) <= 100 THEN '<100m'
                        WHEN COALESCE(TRY_CAST(NULLIF(TRIM(f.committed_usd_m), '') AS DOUBLE), sp.sup_committed) <= 250 THEN '100-250m'
                        WHEN COALESCE(TRY_CAST(NULLIF(TRIM(f.committed_usd_m), '') AS DOUBLE), sp.sup_committed) <= 500 THEN '250-500m'
                        WHEN COALESCE(TRY_CAST(NULLIF(TRIM(f.committed_usd_m), '') AS DOUBLE), sp.sup_committed) <= 1000 THEN '500m-1bn'
                        ELSE '>1bn'
                    END
                ) AS size_group,
                COALESCE(NULLIF(TRIM(f.strategy), ''), sp.sup_strategy) AS strategy,
                CASE
                    WHEN NULLIF(TRIM(f.strategy), '') IS NOT NULL THEN 'vc__funds.strategy'
                    WHEN sp.sup_strategy IS NOT NULL THEN 'supplement_vc_value:fund_vehicles'
                    ELSE NULL
                END AS strategy_src,
                NULLIF(TRIM(f.src), '') AS source,
                'vc' AS src_export,
                f._export_version AS src_version,
                'vc__funds' AS src_table,
                f.fund_id AS src_key
            FROM raw.vc__funds f
            LEFT JOIN raw.vc__funds_size_group sg ON f.fund_id = sg.fund_id
            LEFT JOIN sup_pivot sp ON f.fund_id = sp.fund_id
        ),
        new_sup_funds AS (
            SELECT
                sp.fund_id,
                sp.sup_firm_id AS firm_id,
                sp.sup_fund_name AS fund_name,
                sp.sup_vintage AS vintage,
                sp.sup_committed AS committed_usd_m,
                CASE WHEN sp.sup_committed IS NOT NULL THEN 'supplement_vc_value:fund_generations' ELSE NULL END AS committed_src,
                CASE
                    WHEN sp.sup_committed IS NULL THEN NULL
                    WHEN sp.sup_committed <= 100 THEN '<100m'
                    WHEN sp.sup_committed <= 250 THEN '100-250m'
                    WHEN sp.sup_committed <= 500 THEN '250-500m'
                    WHEN sp.sup_committed <= 1000 THEN '500m-1bn'
                    ELSE '>1bn'
                END AS size_group,
                sp.sup_strategy AS strategy,
                CASE WHEN sp.sup_strategy IS NOT NULL THEN 'supplement_vc_value:fund_vehicles' ELSE NULL END AS strategy_src,
                sp.sup_source AS source,
                'supplement_vc_value' AS src_export,
                'v1.1.0' AS src_version,
                'vc_value__fund_generations' AS src_table,
                sp.fund_id AS src_key
            FROM sup_pivot sp
            LEFT JOIN raw.vc__funds f ON sp.fund_id = f.fund_id
            WHERE f.fund_id IS NULL AND sp.sup_firm_id IS NOT NULL
        )
        INSERT INTO core.funds
        SELECT * FROM existing_funds
        UNION ALL
        SELECT * FROM new_sup_funds
        ORDER BY fund_id;
    """)

    # 3. core.positions (PK = rel_id; never drops rows when fund_id is blank or exit_ref is '-')
    con.execute("DROP TABLE IF EXISTS core.positions;")
    con.execute("""
        CREATE TABLE core.positions (
            rel_id VARCHAR PRIMARY KEY,
            firm_id VARCHAR,
            fund_id VARCHAR,
            exit_ref VARCHAR,
            company_id VARCHAR,
            entry_round VARCHAR,
            entry_date VARCHAR,
            entry_price_usd DOUBLE,
            entry_price_basis VARCHAR,
            entry_amount_usd_m DOUBLE,
            entry_basis VARCHAR,
            stake_pct DOUBLE,
            stake_basis VARCHAR,
            stake_basis_label VARCHAR,
            stake_before_pct DOUBLE,
            stake_after_pct DOUBLE,
            shares DOUBLE,
            shares_basis VARCHAR,
            proceeds_usd_m DOUBLE,
            proceeds_basis VARCHAR,
            acquirer_shares DOUBLE,
            value_basis VARCHAR,
            computed_hold_exit_usd_m DOUBLE,
            computed_hold_y2_usd_m DOUBLE,
            computed_hold_end_usd_m DOUBLE,
            computed_return_on_entry_x DOUBLE,
            computed_return_basis VARCHAR,
            conf VARCHAR,
            src_grade VARCHAR,
            holder_as_filed VARCHAR,
            evidence_ref VARCHAR,
            vc_set VARCHAR,
            vc_set_label VARCHAR,
            fund_basis VARCHAR,
            fund_conf VARCHAR,
            vehicle VARCHAR,
            primary_share VARCHAR,
            ira VARCHAR,
            board_seat VARCHAR,
            est VARCHAR,
            pilot_id VARCHAR,
            gap VARCHAR,
            note VARCHAR,
            src_export VARCHAR,
            src_version VARCHAR,
            src_table VARCHAR,
            src_key VARCHAR
        );
    """)

    sb_case = sql_case_map("NULLIF(TRIM(rel.stake_basis), '')", STAKE_BASIS_LABELS)
    set_case = sql_case_map("NULLIF(TRIM(rel.set), '')", VC_SET_LABELS)

    con.execute(f"""
        WITH fr_first_round AS (
            SELECT
                company_id,
                firm_id,
                round_key AS entry_round,
                entry_date,
                price_per_share_usd AS entry_price_usd,
                price_basis AS entry_price_basis,
                price_ipo_basis_usd AS entry_price_ipo_basis_usd,
                post_money_usd_m AS entry_post_money_usd_m,
                inv_amount_usd_m AS entry_amount_usd_m
            FROM (
                SELECT
                    ri.company_id,
                    ri.firm_id,
                    ri.round_key,
                    COALESCE(r.close_date, ri.entry_date) AS entry_date,
                    r.price_per_share_usd,
                    r.price_basis,
                    r.price_ipo_basis_usd,
                    COALESCE(r.post_money_usd_m, r.implied_post_money_usd_m) AS post_money_usd_m,
                    ri.amount_usd_m AS inv_amount_usd_m,
                    ROW_NUMBER() OVER (
                        PARTITION BY ri.company_id, ri.firm_id
                        ORDER BY COALESCE(r.close_date, ri.entry_date, '9999-99-99') ASC, ri.round_key ASC, ri.round_investor_id ASC
                    ) AS rn
                FROM core.round_investors ri
                LEFT JOIN core.rounds r ON ri.round_id = r.round_id
                WHERE ri.firm_id IS NOT NULL
            ) t
            WHERE rn = 1
        ),
        post_y2 AS (
            SELECT listing_id, stock_multiple_s AS s_y2 FROM core.post_ipo WHERE horizon_code = 'y2'
        ),
        post_end AS (
            SELECT listing_id, stock_multiple_s AS s_end FROM core.post_ipo WHERE horizon_code = 'end'
        ),
        base AS (
            SELECT
                rel.rel_id,
                NULLIF(TRIM(rel.firm_id), '') AS firm_id,
                NULLIF(TRIM(rel.fund_id), '') AS fund_id,
                NULLIF(TRIM(rel.exit_ref), '') AS exit_ref,
                NULLIF(TRIM(rel.company_id), '') AS company_id,
                fr1.entry_round,
                fr1.entry_date,
                fr1.entry_price_usd,
                fr1.entry_price_basis,
                fr1.entry_price_ipo_basis_usd,
                fr1.entry_post_money_usd_m,
                fr1.entry_amount_usd_m,
                CASE WHEN fr1.entry_round IS NOT NULL THEN 'fr_first_round' ELSE NULL END AS entry_basis,
                TRY_CAST(NULLIF(TRIM(rel.stake_pct), '') AS DOUBLE) AS stake_pct,
                NULLIF(TRIM(rel.stake_basis), '') AS stake_basis,
                {sb_case} AS stake_basis_label,
                TRY_CAST(NULLIF(TRIM(rel.shares), '') AS DOUBLE) AS shares,
                NULLIF(TRIM(rel.shares_basis), '') AS shares_basis,
                TRY_CAST(NULLIF(TRIM(rel.proceeds_usd_m), '') AS DOUBLE) AS proceeds_usd_m,
                NULLIF(TRIM(rel.proceeds_basis), '') AS proceeds_basis,
                TRY_CAST(NULLIF(TRIM(rel.acquirer_shares), '') AS DOUBLE) AS acquirer_shares,
                NULLIF(TRIM(rel.conf), '') AS conf,
                NULLIF(TRIM(rel.src_grade), '') AS src_grade,
                NULLIF(TRIM(rel.holder_as_filed), '') AS holder_as_filed,
                NULLIF(TRIM(rel.evidence_ref), '') AS evidence_ref,
                NULLIF(TRIM(rel.set), '') AS vc_set,
                {set_case} AS vc_set_label,
                NULLIF(TRIM(rel.fund_basis), '') AS fund_basis,
                NULLIF(TRIM(rel.fund_conf), '') AS fund_conf,
                NULLIF(TRIM(rel.vehicle), '') AS vehicle,
                NULLIF(TRIM(rel.primary_share), '') AS primary_share,
                NULLIF(TRIM(rel.ira), '') AS ira,
                NULLIF(TRIM(rel.board_seat), '') AS board_seat,
                NULLIF(TRIM(rel.est), '') AS est,
                NULLIF(TRIM(rel.pilot_id), '') AS pilot_id,
                NULLIF(TRIM(rel.gap), '') AS gap,
                NULLIF(TRIM(rel.note), '') AS note,
                rel._export_version,
                l.offer_price_usd,
                l.equity_value_usd_m,
                py2.s_y2,
                pend.s_end
            FROM raw.vc__relationships rel
            LEFT JOIN fr_first_round fr1
                ON NULLIF(TRIM(rel.company_id), '') = fr1.company_id
               AND NULLIF(TRIM(rel.firm_id), '') = fr1.firm_id
            LEFT JOIN core.listings l
                ON NULLIF(TRIM(rel.exit_ref), '') = l.listing_id
            LEFT JOIN post_y2 py2
                ON NULLIF(TRIM(rel.exit_ref), '') = py2.listing_id
            LEFT JOIN post_end pend
                ON NULLIF(TRIM(rel.exit_ref), '') = pend.listing_id
        )
        INSERT INTO core.positions
        SELECT
            rel_id,
            firm_id,
            fund_id,
            exit_ref,
            company_id,
            entry_round,
            entry_date,
            entry_price_usd,
            entry_price_basis,
            entry_amount_usd_m,
            entry_basis,
            stake_pct,
            stake_basis,
            stake_basis_label,
            CASE WHEN stake_basis = 'b' THEN stake_pct ELSE NULL END AS stake_before_pct,
            CASE WHEN stake_basis IN ('a', 'l', 'c') THEN stake_pct ELSE NULL END AS stake_after_pct,
            shares,
            shares_basis,
            proceeds_usd_m,
            proceeds_basis,
            acquirer_shares,
            CASE
                WHEN proceeds_usd_m IS NOT NULL THEN
                    CASE
                        WHEN pilot_id IS NOT NULL OR vc_set IN ('P', 'S') THEN 'pilot'
                        WHEN proceeds_basis IN ('pv', 'sv', 'se', 'sg') THEN 'modelled'
                        ELSE 'filed'
                    END
                WHEN stake_pct IS NOT NULL AND stake_basis IN ('a', 'l') AND equity_value_usd_m IS NOT NULL THEN 'computed_hold'
                ELSE NULL
            END AS value_basis,
            CASE
                WHEN proceeds_usd_m IS NULL AND stake_pct IS NOT NULL AND stake_basis IN ('a', 'l') AND equity_value_usd_m IS NOT NULL
                THEN ROUND((stake_pct / 100.0) * equity_value_usd_m, 4)
                ELSE NULL
            END AS computed_hold_exit_usd_m,
            CASE
                WHEN proceeds_usd_m IS NULL AND stake_pct IS NOT NULL AND stake_basis IN ('a', 'l') AND equity_value_usd_m IS NOT NULL AND s_y2 IS NOT NULL
                THEN ROUND((stake_pct / 100.0) * equity_value_usd_m * s_y2, 4)
                ELSE NULL
            END AS computed_hold_y2_usd_m,
            CASE
                WHEN proceeds_usd_m IS NULL AND stake_pct IS NOT NULL AND stake_basis IN ('a', 'l') AND equity_value_usd_m IS NOT NULL AND s_end IS NOT NULL
                THEN ROUND((stake_pct / 100.0) * equity_value_usd_m * s_end, 4)
                ELSE NULL
            END AS computed_hold_end_usd_m,
            CASE
                WHEN entry_price_ipo_basis_usd IS NOT NULL AND entry_price_ipo_basis_usd > 0 AND offer_price_usd IS NOT NULL AND offer_price_usd > 0
                THEN ROUND(offer_price_usd / entry_price_ipo_basis_usd, 4)
                WHEN entry_post_money_usd_m IS NOT NULL AND entry_post_money_usd_m > 0 AND equity_value_usd_m IS NOT NULL AND equity_value_usd_m > 0
                THEN ROUND(equity_value_usd_m / entry_post_money_usd_m, 4)
                ELSE NULL
            END AS computed_return_on_entry_x,
            CASE
                WHEN entry_price_ipo_basis_usd IS NOT NULL AND entry_price_ipo_basis_usd > 0 AND offer_price_usd IS NOT NULL AND offer_price_usd > 0
                THEN 'price_ipo_basis'
                WHEN entry_post_money_usd_m IS NOT NULL AND entry_post_money_usd_m > 0 AND equity_value_usd_m IS NOT NULL AND equity_value_usd_m > 0
                THEN 'valuation'
                ELSE NULL
            END AS computed_return_basis,
            conf,
            src_grade,
            holder_as_filed,
            evidence_ref,
            vc_set,
            vc_set_label,
            fund_basis,
            fund_conf,
            vehicle,
            primary_share,
            ira,
            board_seat,
            est,
            pilot_id,
            gap,
            note,
            'vc' AS src_export,
            _export_version AS src_version,
            'vc__relationships' AS src_table,
            rel_id AS src_key
        FROM base
        UNION ALL
        SELECT
            sp.rel_id,
            sp.firm_id,
            sp.fund_id,
            sp.exit_ref,
            sp.company_id,
            fr1.entry_round,
            fr1.entry_date,
            fr1.entry_price_usd,
            fr1.entry_price_basis,
            fr1.entry_amount_usd_m,
            CASE WHEN fr1.entry_round IS NOT NULL THEN 'fr_first_round' ELSE NULL END AS entry_basis,
            sp.stake_after_pct AS stake_pct,
            sp.stake_basis,
            'after_offering' AS stake_basis_label,
            sp.stake_before_pct,
            sp.stake_after_pct,
            sp.shares,
            sp.shares_basis,
            sp.proceeds_usd_m,
            NULL AS proceeds_basis,
            NULL AS acquirer_shares,
            CASE
                WHEN sp.proceeds_usd_m IS NOT NULL THEN 'filed'
                WHEN sp.stake_after_pct IS NOT NULL AND sp.stake_basis IN ('a', 'l') AND l.equity_value_usd_m IS NOT NULL THEN 'computed_hold'
                ELSE NULL
            END AS value_basis,
            CASE
                WHEN sp.proceeds_usd_m IS NULL AND sp.stake_after_pct IS NOT NULL AND sp.stake_basis IN ('a', 'l') AND l.equity_value_usd_m IS NOT NULL
                THEN ROUND((sp.stake_after_pct / 100.0) * l.equity_value_usd_m, 4)
                ELSE NULL
            END AS computed_hold_exit_usd_m,
            CASE
                WHEN sp.proceeds_usd_m IS NULL AND sp.stake_after_pct IS NOT NULL AND sp.stake_basis IN ('a', 'l') AND l.equity_value_usd_m IS NOT NULL AND py2.s_y2 IS NOT NULL
                THEN ROUND((sp.stake_after_pct / 100.0) * l.equity_value_usd_m * py2.s_y2, 4)
                ELSE NULL
            END AS computed_hold_y2_usd_m,
            CASE
                WHEN sp.proceeds_usd_m IS NULL AND sp.stake_after_pct IS NOT NULL AND sp.stake_basis IN ('a', 'l') AND l.equity_value_usd_m IS NOT NULL AND pend.s_end IS NOT NULL
                THEN ROUND((sp.stake_after_pct / 100.0) * l.equity_value_usd_m * pend.s_end, 4)
                ELSE NULL
            END AS computed_hold_end_usd_m,
            CASE
                WHEN fr1.entry_price_ipo_basis_usd IS NOT NULL AND fr1.entry_price_ipo_basis_usd > 0 AND l.offer_price_usd IS NOT NULL AND l.offer_price_usd > 0
                THEN ROUND(l.offer_price_usd / fr1.entry_price_ipo_basis_usd, 4)
                WHEN fr1.entry_post_money_usd_m IS NOT NULL AND fr1.entry_post_money_usd_m > 0 AND l.equity_value_usd_m IS NOT NULL AND l.equity_value_usd_m > 0
                THEN ROUND(l.equity_value_usd_m / fr1.entry_post_money_usd_m, 4)
                ELSE NULL
            END AS computed_return_on_entry_x,
            CASE
                WHEN fr1.entry_price_ipo_basis_usd IS NOT NULL AND fr1.entry_price_ipo_basis_usd > 0 AND l.offer_price_usd IS NOT NULL AND l.offer_price_usd > 0
                THEN 'price_ipo_basis'
                WHEN fr1.entry_post_money_usd_m IS NOT NULL AND fr1.entry_post_money_usd_m > 0 AND l.equity_value_usd_m IS NOT NULL AND l.equity_value_usd_m > 0
                THEN 'valuation'
                ELSE NULL
            END AS computed_return_basis,
            sp.confidence AS conf,
            'A' AS src_grade,
            sp.holder_as_stated AS holder_as_filed,
            '424B4 ' || sp.accession_number AS evidence_ref,
            NULL AS vc_set,
            NULL AS vc_set_label,
            CASE WHEN sp.fund_id IS NOT NULL THEN 'prospectus_single_fund' ELSE NULL END AS fund_basis,
            CASE WHEN sp.fund_id IS NOT NULL THEN 'H' ELSE NULL END AS fund_conf,
            sp.vehicle,
            NULL AS primary_share,
            NULL AS ira,
            NULL AS board_seat,
            NULL AS est,
            NULL AS pilot_id,
            NULL AS gap,
            sp.exact_passage AS note,
            'supplement_edgar' AS src_export,
            sp.access_date AS src_version,
            'ops.supplements_positions' AS src_table,
            sp.rel_id AS src_key
        FROM ops.supplements_positions sp
        LEFT JOIN fr_first_round fr1
            ON sp.company_id = fr1.company_id
           AND sp.firm_id = fr1.firm_id
        LEFT JOIN core.listings l
            ON sp.exit_ref = l.listing_id
        LEFT JOIN post_y2 py2
            ON sp.exit_ref = py2.listing_id
        LEFT JOIN post_end pend
            ON sp.exit_ref = pend.listing_id
        ORDER BY rel_id;
    """)

    n_firms = con.execute("SELECT COUNT(*) FROM core.firms").fetchone()[0]
    n_funds = con.execute("SELECT COUNT(*) FROM core.funds").fetchone()[0]
    n_pos = con.execute("SELECT COUNT(*) FROM core.positions").fetchone()[0]
    return n_firms, n_funds, n_pos
