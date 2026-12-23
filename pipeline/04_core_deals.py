"""Step 04: Build core.deals from raw.ma__deals (+ raw.ma__booked)."""
from __future__ import annotations

import duckdb

from common import DEAL_STATUS_LABELS, VALUE_SCOPE_LABELS, sql_case_map


def build_deals(con: duckdb.DuckDBPyConnection) -> int:
    con.execute("DROP TABLE IF EXISTS core.deals;")
    con.execute("""
        CREATE TABLE core.deals (
            deal_id VARCHAR PRIMARY KEY,
            company_id VARCHAR,
            name VARCHAR,
            acquirer VARCHAR,
            acquirer_key VARCHAR,
            acquirer_type VARCHAR,
            acquirer_ticker VARCHAR,
            acquirer_parent VARCHAR,
            announced_date VARCHAR,
            closed_date VARCHAR,
            closed_basis VARCHAR,
            status VARCHAR,
            status_label VARCHAR,
            value_usd_m DOUBLE,
            value_basis VARCHAR,
            value_type VARCHAR,
            value_scope VARCHAR,
            value_scope_label VARCHAR,
            value_local_m DOUBLE,
            value_ccy VARCHAR,
            stake_pct DOUBLE,
            upfront_usd_m DOUBLE,
            contingent_max_usd_m DOUBLE,
            cash_pct DOUBLE,
            consideration VARCHAR,
            terms VARCHAR,
            backing VARCHAR,
            sector_group VARCHAR,
            sector_detail VARCHAR,
            hq_country VARCHAR,
            hq_state VARCHAR,
            hq_city VARCHAR,
            founded_year INTEGER,
            capital_raised_usd_m DOUBLE,
            us_investor VARCHAR,
            booked_consideration_usd_m DOUBLE,
            booked_goodwill_usd_m DOUBLE,
            booked_period VARCHAR,
            booked_ref VARCHAR,
            conf VARCHAR,
            src_grade VARCHAR,
            gap VARCHAR,
            note VARCHAR,
            src_export VARCHAR,
            src_version VARCHAR,
            src_table VARCHAR,
            src_key VARCHAR
        );
    """)

    status_case = sql_case_map("NULLIF(TRIM(d.status), '')", DEAL_STATUS_LABELS)
    scope_case = sql_case_map("NULLIF(TRIM(d.value_scope), '')", VALUE_SCOPE_LABELS)

    con.execute(f"""
        INSERT INTO core.deals
        SELECT
            d.deal_id,
            NULLIF(TRIM(d.company_id), '') AS company_id,
            NULLIF(TRIM(d.name), '') AS name,
            NULLIF(TRIM(d.acquirer), '') AS acquirer,
            NULLIF(TRIM(d.acquirer_key), '') AS acquirer_key,
            NULLIF(TRIM(d.acquirer_type), '') AS acquirer_type,
            NULLIF(TRIM(d.acquirer_ticker), '') AS acquirer_ticker,
            NULLIF(TRIM(d.acquirer_parent), '') AS acquirer_parent,
            NULLIF(TRIM(d.announced_date), '') AS announced_date,
            NULLIF(TRIM(d.closed_date), '') AS closed_date,
            NULLIF(TRIM(d.closed_basis), '') AS closed_basis,
            NULLIF(TRIM(d.status), '') AS status,
            {status_case} AS status_label,
            TRY_CAST(NULLIF(TRIM(d.value_usd_m), '') AS DOUBLE) AS value_usd_m,
            NULLIF(TRIM(d.value_basis), '') AS value_basis,
            NULLIF(TRIM(d.value_type), '') AS value_type,
            NULLIF(TRIM(d.value_scope), '') AS value_scope,
            {scope_case} AS value_scope_label,
            TRY_CAST(NULLIF(TRIM(d.value_local_m), '') AS DOUBLE) AS value_local_m,
            NULLIF(TRIM(d.value_ccy), '') AS value_ccy,
            TRY_CAST(NULLIF(TRIM(d.stake_pct), '') AS DOUBLE) AS stake_pct,
            TRY_CAST(NULLIF(TRIM(d.upfront_usd_m), '') AS DOUBLE) AS upfront_usd_m,
            TRY_CAST(NULLIF(TRIM(d.contingent_max_usd_m), '') AS DOUBLE) AS contingent_max_usd_m,
            TRY_CAST(NULLIF(TRIM(d.cash_pct), '') AS DOUBLE) AS cash_pct,
            NULLIF(TRIM(d.consideration), '') AS consideration,
            NULLIF(TRIM(d.terms), '') AS terms,
            NULLIF(TRIM(d.backing), '') AS backing,
            NULLIF(TRIM(d.sector_group), '') AS sector_group,
            NULLIF(TRIM(d.sector_detail), '') AS sector_detail,
            NULLIF(TRIM(d.hq_country), '') AS hq_country,
            NULLIF(TRIM(d.hq_state), '') AS hq_state,
            NULLIF(TRIM(d.hq_city), '') AS hq_city,
            TRY_CAST(NULLIF(TRIM(d.founded_year), '') AS INTEGER) AS founded_year,
            TRY_CAST(NULLIF(TRIM(d.capital_raised_usd_m), '') AS DOUBLE) AS capital_raised_usd_m,
            NULLIF(TRIM(d.us_investor), '') AS us_investor,
            TRY_CAST(NULLIF(TRIM(b.booked_consideration_usd_m), '') AS DOUBLE) AS booked_consideration_usd_m,
            TRY_CAST(NULLIF(TRIM(b.booked_goodwill_usd_m), '') AS DOUBLE) AS booked_goodwill_usd_m,
            NULLIF(TRIM(b.booked_period), '') AS booked_period,
            NULLIF(TRIM(b.booked_ref), '') AS booked_ref,
            NULLIF(TRIM(d.conf), '') AS conf,
            NULLIF(TRIM(d.src_grade), '') AS src_grade,
            NULLIF(TRIM(d.gap), '') AS gap,
            NULLIF(TRIM(d.note), '') AS note,
            'ma' AS src_export,
            d._export_version AS src_version,
            'ma__deals' AS src_table,
            d.deal_id AS src_key
        FROM raw.ma__deals d
        LEFT JOIN raw.ma__booked b ON d.deal_id = b.deal_id
        ORDER BY d.deal_id;
    """)

    return con.execute("SELECT COUNT(*) FROM core.deals").fetchone()[0]
