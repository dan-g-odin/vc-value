"""Step 05: Build core.rounds and core.round_investors."""
from __future__ import annotations

import duckdb

from common import ROUND_TYPE_LABELS, sql_case_map


def build_rounds(con: duckdb.DuckDBPyConnection) -> tuple[int, int]:
    con.execute("DROP TABLE IF EXISTS core.rounds;")
    con.execute("""
        CREATE TABLE core.rounds (
            round_id VARCHAR PRIMARY KEY,
            company_id VARCHAR NOT NULL,
            round_key VARCHAR NOT NULL,
            close_date VARCHAR,
            date_basis VARCHAR,
            series VARCHAR,
            round_type VARCHAR,
            round_type_label VARCHAR,
            amount_usd_m DOUBLE,
            amount_basis VARCHAR,
            computed_pre_money_usd_m DOUBLE,
            post_money_usd_m DOUBLE,
            post_money_basis VARCHAR,
            implied_post_money_usd_m DOUBLE,
            price_per_share_usd DOUBLE,
            price_basis VARCHAR,
            price_as_issued_usd DOUBLE,
            price_ipo_basis_usd DOUBLE,
            shares_issued DOUBLE,
            source VARCHAR,
            src_grade VARCHAR,
            conf VARCHAR,
            last_private BOOLEAN,
            gap VARCHAR,
            note VARCHAR,
            src_export VARCHAR,
            src_version VARCHAR,
            src_table VARCHAR,
            src_key VARCHAR
        );
    """)

    type_case = sql_case_map("NULLIF(TRIM(r.type), '')", ROUND_TYPE_LABELS)

    con.execute(f"""
        WITH base AS (
            SELECT
                r.company_id || '::' || r.round_key AS round_id,
                r.company_id,
                r.round_key,
                NULLIF(TRIM(r.close_date), '') AS close_date,
                NULLIF(TRIM(r.date_basis), '') AS date_basis,
                NULLIF(TRIM(r.series), '') AS series,
                NULLIF(TRIM(r.type), '') AS round_type,
                {type_case} AS round_type_label,
                TRY_CAST(NULLIF(TRIM(r.amount_usd_m), '') AS DOUBLE) AS amount_usd_m,
                NULLIF(TRIM(r.amount_basis), '') AS amount_basis,
                TRY_CAST(NULLIF(TRIM(r.post_money_usd_m), '') AS DOUBLE) AS post_money_usd_m,
                NULLIF(TRIM(r.post_money_basis), '') AS post_money_basis,
                TRY_CAST(NULLIF(TRIM(ipm.implied_post_money_usd_m), '') AS DOUBLE) AS implied_post_money_usd_m,
                TRY_CAST(NULLIF(TRIM(r.price_per_share_usd), '') AS DOUBLE) AS price_per_share_usd,
                NULLIF(TRIM(r.price_basis), '') AS price_basis,
                TRY_CAST(NULLIF(TRIM(r.shares_issued), '') AS DOUBLE) AS shares_issued,
                NULLIF(TRIM(r.src), '') AS source,
                NULLIF(TRIM(r.src_grade), '') AS src_grade,
                NULLIF(TRIM(r.conf), '') AS conf,
                NULLIF(TRIM(r.gap), '') AS gap,
                NULLIF(TRIM(r.note), '') AS note,
                r._export_version,
                c.primary_exit_date
            FROM raw.fr__rounds r
            LEFT JOIN raw.fr__implied_post_money ipm
                ON r.company_id = ipm.company_id AND r.round_key = ipm.round_key
            LEFT JOIN core.companies c
                ON r.company_id = c.company_id
        ),
        ranked_last AS (
            SELECT
                round_id,
                ROW_NUMBER() OVER (
                    PARTITION BY company_id
                    ORDER BY
                        CASE
                            WHEN close_date IS NOT NULL
                             AND (primary_exit_date IS NULL OR close_date < primary_exit_date)
                            THEN 0 ELSE 1
                        END ASC,
                        COALESCE(close_date, '0000-00-00') DESC,
                        CASE WHEN post_money_usd_m IS NOT NULL OR implied_post_money_usd_m IS NOT NULL THEN 0 ELSE 1 END ASC,
                        CASE WHEN round_type = 'e' THEN 0 ELSE 1 END ASC,
                        round_key DESC
                ) AS rn_last
            FROM base
            WHERE close_date IS NOT NULL
               OR post_money_usd_m IS NOT NULL
               OR amount_usd_m IS NOT NULL
        )
        INSERT INTO core.rounds
        SELECT
            b.round_id,
            b.company_id,
            b.round_key,
            b.close_date,
            b.date_basis,
            b.series,
            b.round_type,
            b.round_type_label,
            b.amount_usd_m,
            b.amount_basis,
            CASE
                WHEN b.post_money_usd_m IS NOT NULL AND b.amount_usd_m IS NOT NULL AND b.post_money_usd_m >= b.amount_usd_m
                THEN ROUND(b.post_money_usd_m - b.amount_usd_m, 4)
                ELSE NULL
            END AS computed_pre_money_usd_m,
            b.post_money_usd_m,
            b.post_money_basis,
            b.implied_post_money_usd_m,
            b.price_per_share_usd,
            b.price_basis,
            CASE WHEN b.price_basis = 'i' THEN b.price_per_share_usd ELSE NULL END AS price_as_issued_usd,
            CASE WHEN b.price_basis = 'x' THEN b.price_per_share_usd ELSE NULL END AS price_ipo_basis_usd,
            b.shares_issued,
            b.source,
            b.src_grade,
            b.conf,
            COALESCE(rl.rn_last = 1, FALSE) AS last_private,
            b.gap,
            b.note,
            'fr' AS src_export,
            b._export_version AS src_version,
            'fr__rounds' AS src_table,
            b.round_id AS src_key
        FROM base b
        LEFT JOIN ranked_last rl ON b.round_id = rl.round_id
        ORDER BY b.round_id;
    """)

    con.execute("DROP TABLE IF EXISTS core.round_investors;")
    con.execute("""
        CREATE TABLE core.round_investors (
            round_investor_id VARCHAR PRIMARY KEY,
            round_id VARCHAR NOT NULL,
            company_id VARCHAR NOT NULL,
            round_key VARCHAR NOT NULL,
            firm_id VARCHAR,
            fund_id VARCHAR,
            investor_as_stated VARCHAR,
            role VARCHAR,
            is_lead BOOLEAN,
            amount_usd_m DOUBLE,
            shares DOUBLE,
            basis VARCHAR,
            est VARCHAR,
            entry_date VARCHAR,
            source VARCHAR,
            gap VARCHAR,
            note VARCHAR,
            src_export VARCHAR,
            src_version VARCHAR,
            src_table VARCHAR,
            src_key VARCHAR
        );
    """)

    con.execute("""
        INSERT INTO core.round_investors
        SELECT
            company_id || '::' || round_key || '::' || CAST(_row_no AS VARCHAR) AS round_investor_id,
            company_id || '::' || round_key AS round_id,
            company_id,
            round_key,
            NULLIF(TRIM(firm_id), '') AS firm_id,
            NULLIF(TRIM(fund_id), '') AS fund_id,
            NULLIF(TRIM(investor_as_stated), '') AS investor_as_stated,
            NULLIF(TRIM(role), '') AS role,
            CASE
                WHEN NULLIF(TRIM(role), '') IN ('L', 'C') THEN TRUE
                WHEN NULLIF(TRIM(role), '') = 'P' THEN FALSE
                ELSE NULL
            END AS is_lead,
            TRY_CAST(NULLIF(TRIM(amount_usd_m), '') AS DOUBLE) AS amount_usd_m,
            TRY_CAST(NULLIF(TRIM(shares), '') AS DOUBLE) AS shares,
            NULLIF(TRIM(basis), '') AS basis,
            NULLIF(TRIM(est), '') AS est,
            NULLIF(TRIM(entry_date), '') AS entry_date,
            NULLIF(TRIM(src), '') AS source,
            NULLIF(TRIM(gap), '') AS gap,
            NULLIF(TRIM(note), '') AS note,
            'fr' AS src_export,
            _export_version AS src_version,
            'fr__round_investors' AS src_table,
            company_id || '::' || round_key || '::' || CAST(_row_no AS VARCHAR) AS src_key
        FROM raw.fr__round_investors
        ORDER BY company_id, round_key, _row_no;
    """)

    n_rounds = con.execute("SELECT COUNT(*) FROM core.rounds").fetchone()[0]
    n_ri = con.execute("SELECT COUNT(*) FROM core.round_investors").fetchone()[0]
    return n_rounds, n_ri
