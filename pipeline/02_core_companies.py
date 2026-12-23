"""Step 02: Build core.companies spine with Section 4 ownership & private-capital conflict rules."""
from __future__ import annotations

import duckdb


def build_companies(con: duckdb.DuckDBPyConnection) -> int:
    con.execute("DROP TABLE IF EXISTS core.companies;")
    con.execute("""
        CREATE TABLE core.companies (
            company_id VARCHAR PRIMARY KEY,
            name VARCHAR,
            sector_group VARCHAR,
            sector_detail VARCHAR,
            hq_country VARCHAR,
            hq_state VARCHAR,
            hq_city VARCHAR,
            founded_year INTEGER,
            founded_basis VARCHAR,
            status VARCHAR,
            primary_exit_ref VARCHAR,
            primary_exit_type VARCHAR,
            primary_exit_date VARCHAR,
            n_listings INTEGER,
            n_deals INTEGER,
            in_ipo BOOLEAN,
            in_post BOOLEAN,
            in_ma BOOLEAN,
            in_fr BOOLEAN,
            in_vc BOOLEAN,
            fr_depth VARCHAR,
            private_capital_usd_m DOUBLE,
            private_capital_src VARCHAR,
            private_capital_fr_usd_m DOUBLE,
            private_capital_ipo_usd_m DOUBLE,
            private_capital_ma_usd_m DOUBLE,
            private_capital_conflict_gt20pct BOOLEAN,
            src_export VARCHAR,
            src_version VARCHAR,
            src_table VARCHAR,
            src_key VARCHAR
        );
    """)

    con.execute("""
        WITH spine AS (
            SELECT DISTINCT NULLIF(TRIM(company_id), '') AS company_id FROM raw.ipo__listings WHERE NULLIF(TRIM(company_id), '') IS NOT NULL
            UNION
            SELECT DISTINCT NULLIF(TRIM(company_id), '') AS company_id FROM raw.ma__deals WHERE NULLIF(TRIM(company_id), '') IS NOT NULL
            UNION
            SELECT DISTINCT NULLIF(TRIM(company_id), '') AS company_id FROM raw.fr__companies WHERE NULLIF(TRIM(company_id), '') IS NOT NULL
        ),
        ipo_ranked AS (
            SELECT
                l.company_id,
                l.listing_id,
                NULLIF(TRIM(l.name), '') AS name,
                NULLIF(TRIM(l.listing_date), '') AS listing_date,
                TRY_CAST(NULLIF(TRIM(l.founded_year), '') AS INTEGER) AS founded_year,
                NULLIF(TRIM(l.founded_basis), '') AS founded_basis,
                NULLIF(TRIM(COALESCE(NULLIF(TRIM(p.sector_group), ''), NULLIF(TRIM(dl.sector_group), ''))), '') AS sector_group,
                NULLIF(TRIM(p.sector_detail), '') AS sector_detail,
                NULLIF(TRIM(p.hq_country), '') AS hq_country,
                NULLIF(TRIM(p.hq_state), '') AS hq_state,
                NULLIF(TRIM(p.hq_city), '') AS hq_city,
                TRY_CAST(NULLIF(TRIM(p.capital_raised_usd_m), '') AS DOUBLE) AS capital_raised_usd_m,
                l._export_version,
                ROW_NUMBER() OVER (
                    PARTITION BY l.company_id
                    ORDER BY COALESCE(NULLIF(TRIM(l.listing_date), ''), '9999-99-99') ASC, l.listing_id ASC
                ) AS rn
            FROM raw.ipo__listings l
            LEFT JOIN raw.ipo__profile p ON l.listing_id = p.listing_id
            LEFT JOIN raw.ipo__derived_listing dl ON l.listing_id = dl.listing_id
        ),
        ipo_first AS (
            SELECT * FROM ipo_ranked WHERE rn = 1
        ),
        ipo_cnt AS (
            SELECT company_id, COUNT(*) AS n_listings FROM raw.ipo__listings GROUP BY company_id
        ),
        ma_ranked AS (
            SELECT
                company_id,
                deal_id,
                NULLIF(TRIM(name), '') AS name,
                COALESCE(NULLIF(TRIM(closed_date), ''), NULLIF(TRIM(announced_date), '')) AS deal_date,
                TRY_CAST(NULLIF(TRIM(founded_year), '') AS INTEGER) AS founded_year,
                NULLIF(TRIM(sector_group), '') AS sector_group,
                NULLIF(TRIM(sector_detail), '') AS sector_detail,
                NULLIF(TRIM(hq_country), '') AS hq_country,
                NULLIF(TRIM(hq_state), '') AS hq_state,
                NULLIF(TRIM(hq_city), '') AS hq_city,
                TRY_CAST(NULLIF(TRIM(capital_raised_usd_m), '') AS DOUBLE) AS capital_raised_usd_m,
                _export_version,
                ROW_NUMBER() OVER (
                    PARTITION BY company_id
                    ORDER BY COALESCE(NULLIF(TRIM(closed_date), ''), NULLIF(TRIM(announced_date), ''), '9999-99-99') ASC, deal_id ASC
                ) AS rn
            FROM raw.ma__deals
        ),
        ma_first AS (
            SELECT * FROM ma_ranked WHERE rn = 1
        ),
        ma_cnt AS (
            SELECT company_id, COUNT(*) AS n_deals FROM raw.ma__deals GROUP BY company_id
        ),
        all_exits AS (
            SELECT company_id, listing_id AS exit_ref, 'listing' AS exit_type, NULLIF(TRIM(listing_date), '') AS exit_date
            FROM raw.ipo__listings
            UNION ALL
            SELECT company_id, deal_id AS exit_ref, 'deal' AS exit_type,
                   COALESCE(NULLIF(TRIM(closed_date), ''), NULLIF(TRIM(announced_date), '')) AS exit_date
            FROM raw.ma__deals
        ),
        primary_exit AS (
            SELECT company_id, exit_ref, exit_type, exit_date
            FROM (
                SELECT *,
                    ROW_NUMBER() OVER (
                        PARTITION BY company_id
                        ORDER BY COALESCE(exit_date, '9999-99-99') ASC, exit_ref ASC
                    ) AS rn
                FROM all_exits
            ) t WHERE rn = 1
        ),
        fr_comp AS (
            SELECT
                c.company_id,
                NULLIF(TRIM(c.name), '') AS name,
                NULLIF(TRIM(c.depth), '') AS fr_depth,
                TRY_CAST(NULLIF(TRIM(ct.raised_usd_m), '') AS DOUBLE) AS fr_raised_usd_m,
                NULLIF(TRIM(ct.depth), '') AS ct_depth,
                c._export_version
            FROM raw.fr__companies c
            LEFT JOIN raw.fr__company_totals ct ON c.company_id = ct.company_id
        ),
        post_comp AS (
            SELECT DISTINCT company_id FROM raw.post__listings_ref WHERE NULLIF(TRIM(company_id), '') IS NOT NULL
        ),
        vc_comp AS (
            SELECT
                company_id,
                NULLIF(TRIM(status), '') AS vc_status
            FROM raw.vc__companies
        ),
        assembled AS (
            SELECT
                s.company_id,
                COALESCE(i.name, m.name, f.name) AS name,
                COALESCE(i.sector_group, m.sector_group) AS sector_group,
                COALESCE(i.sector_detail, m.sector_detail) AS sector_detail,
                COALESCE(i.hq_country, m.hq_country) AS hq_country,
                COALESCE(i.hq_state, m.hq_state) AS hq_state,
                COALESCE(i.hq_city, m.hq_city) AS hq_city,
                COALESCE(i.founded_year, m.founded_year) AS founded_year,
                CASE WHEN i.founded_year IS NOT NULL THEN i.founded_basis ELSE NULL END AS founded_basis,
                COALESCE(
                    v.vc_status,
                    CASE
                        WHEN pe.exit_type = 'listing' THEN 'listed'
                        WHEN pe.exit_type = 'deal' THEN 'acquired'
                        ELSE NULL
                    END
                ) AS status,
                pe.exit_ref AS primary_exit_ref,
                pe.exit_type AS primary_exit_type,
                pe.exit_date AS primary_exit_date,
                COALESCE(ic.n_listings, 0)::INTEGER AS n_listings,
                COALESCE(mc.n_deals, 0)::INTEGER AS n_deals,
                (i.company_id IS NOT NULL) AS in_ipo,
                (pc.company_id IS NOT NULL) AS in_post,
                (m.company_id IS NOT NULL) AS in_ma,
                (f.company_id IS NOT NULL) AS in_fr,
                (v.company_id IS NOT NULL) AS in_vc,
                f.fr_depth,
                CASE
                    WHEN f.ct_depth = 'F' AND f.fr_raised_usd_m IS NOT NULL THEN f.fr_raised_usd_m
                    WHEN i.capital_raised_usd_m IS NOT NULL THEN i.capital_raised_usd_m
                    WHEN m.capital_raised_usd_m IS NOT NULL THEN m.capital_raised_usd_m
                    ELSE NULL
                END AS private_capital_usd_m,
                CASE
                    WHEN f.ct_depth = 'F' AND f.fr_raised_usd_m IS NOT NULL THEN 'fr__company_totals.raised_usd_m (depth=F)'
                    WHEN i.capital_raised_usd_m IS NOT NULL THEN 'ipo__profile.capital_raised_usd_m'
                    WHEN m.capital_raised_usd_m IS NOT NULL THEN 'ma__deals.capital_raised_usd_m'
                    ELSE NULL
                END AS private_capital_src,
                f.fr_raised_usd_m AS private_capital_fr_usd_m,
                i.capital_raised_usd_m AS private_capital_ipo_usd_m,
                m.capital_raised_usd_m AS private_capital_ma_usd_m,
                CASE
                    WHEN (
                        f.fr_raised_usd_m IS NOT NULL AND i.capital_raised_usd_m IS NOT NULL
                        AND GREATEST(f.fr_raised_usd_m, i.capital_raised_usd_m) > 0
                        AND ABS(f.fr_raised_usd_m - i.capital_raised_usd_m) / GREATEST(f.fr_raised_usd_m, i.capital_raised_usd_m) > 0.20
                    ) OR (
                        f.fr_raised_usd_m IS NOT NULL AND m.capital_raised_usd_m IS NOT NULL
                        AND GREATEST(f.fr_raised_usd_m, m.capital_raised_usd_m) > 0
                        AND ABS(f.fr_raised_usd_m - m.capital_raised_usd_m) / GREATEST(f.fr_raised_usd_m, m.capital_raised_usd_m) > 0.20
                    ) OR (
                        i.capital_raised_usd_m IS NOT NULL AND m.capital_raised_usd_m IS NOT NULL
                        AND GREATEST(i.capital_raised_usd_m, m.capital_raised_usd_m) > 0
                        AND ABS(i.capital_raised_usd_m - m.capital_raised_usd_m) / GREATEST(i.capital_raised_usd_m, m.capital_raised_usd_m) > 0.20
                    ) THEN TRUE
                    ELSE FALSE
                END AS private_capital_conflict_gt20pct,
                CASE
                    WHEN i.company_id IS NOT NULL THEN 'ipo'
                    WHEN m.company_id IS NOT NULL THEN 'ma'
                    ELSE 'fr'
                END AS src_export,
                CASE
                    WHEN i.company_id IS NOT NULL THEN i._export_version
                    WHEN m.company_id IS NOT NULL THEN m._export_version
                    ELSE f._export_version
                END AS src_version,
                CASE
                    WHEN i.company_id IS NOT NULL THEN 'ipo__listings'
                    WHEN m.company_id IS NOT NULL THEN 'ma__deals'
                    ELSE 'fr__companies'
                END AS src_table,
                s.company_id AS src_key
            FROM spine s
            LEFT JOIN ipo_first i ON s.company_id = i.company_id
            LEFT JOIN ipo_cnt ic ON s.company_id = ic.company_id
            LEFT JOIN ma_first m ON s.company_id = m.company_id
            LEFT JOIN ma_cnt mc ON s.company_id = mc.company_id
            LEFT JOIN primary_exit pe ON s.company_id = pe.company_id
            LEFT JOIN fr_comp f ON s.company_id = f.company_id
            LEFT JOIN post_comp pc ON s.company_id = pc.company_id
            LEFT JOIN vc_comp v ON s.company_id = v.company_id
        )
        INSERT INTO core.companies
        SELECT * FROM assembled ORDER BY company_id;
    """)

    return con.execute("SELECT COUNT(*) FROM core.companies").fetchone()[0]
