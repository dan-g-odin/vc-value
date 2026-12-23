"""Step 08b: Export PostgreSQL-portable schema.sql, Frictionless datapackage.json, and candidate_overrides.md."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import duckdb

from common import BUILD_DATE

DUCK_TO_PG = {
    "VARCHAR": "TEXT",
    "DOUBLE": "DOUBLE PRECISION",
    "INTEGER": "INTEGER",
    "BIGINT": "BIGINT",
    "BOOLEAN": "BOOLEAN",
    "DATE": "DATE",
}

DUCK_TO_FRICTIONLESS = {
    "VARCHAR": "string",
    "DOUBLE": "number",
    "INTEGER": "integer",
    "BIGINT": "integer",
    "BOOLEAN": "boolean",
    "DATE": "date",
}

CORE_PKS = {
    "companies": ["company_id"],
    "rounds": ["round_id"],
    "round_investors": ["round_investor_id"],
    "listings": ["listing_id"],
    "post_ipo": ["listing_id", "horizon_code"],
    "deals": ["deal_id"],
    "firms": ["firm_id"],
    "funds": ["fund_id"],
    "positions": ["rel_id"],
}

# Enforceable FKs that hold 100% cleanly without dropping orphans
ENFORCEABLE_FKS = {
    "listings": [("company_id", "core.companies", "company_id")],
    "deals": [("company_id", "core.companies", "company_id")],
    "rounds": [("company_id", "core.companies", "company_id")],
    "round_investors": [("round_id", "core.rounds", "round_id"), ("company_id", "core.companies", "company_id")],
    "funds": [("firm_id", "core.firms", "firm_id")],
}

CORE_INDEXES = [
    ("idx_listings_company", "core.listings", ["company_id"]),
    ("idx_post_ipo_listing", "core.post_ipo", ["listing_id"]),
    ("idx_deals_company", "core.deals", ["company_id"]),
    ("idx_rounds_company", "core.rounds", ["company_id"]),
    ("idx_round_inv_round", "core.round_investors", ["round_id"]),
    ("idx_round_inv_firm", "core.round_investors", ["firm_id"]),
    ("idx_funds_firm", "core.funds", ["firm_id"]),
    ("idx_positions_firm", "core.positions", ["firm_id"]),
    ("idx_positions_fund", "core.positions", ["fund_id"]),
    ("idx_positions_exit", "core.positions", ["exit_ref"]),
    ("idx_positions_company", "core.positions", ["company_id"]),
]


def write_schema_sql(con: duckdb.DuckDBPyConnection, out_dir: str) -> str:
    lines = [
        f"-- PostgreSQL-portable DDL for Five-Export Investment-Performance Database (Build {BUILD_DATE})",
        "-- Generated deterministically from DuckDB schemas: raw, core, views, ops",
        "",
        "CREATE SCHEMA IF NOT EXISTS raw;",
        "CREATE SCHEMA IF NOT EXISTS core;",
        "CREATE SCHEMA IF NOT EXISTS views;",
        "CREATE SCHEMA IF NOT EXISTS ops;",
        "",
    ]

    for schema in ("core", "ops"):
        tbls = [
            r[0] for r in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = ? AND table_type = 'BASE TABLE' ORDER BY table_name",
                [schema],
            ).fetchall()
        ]
        lines.append(f"-- ==================== SCHEMA: {schema} ====================")
        lines.append("")
        for tbl in tbls:
            cols = con.execute(f'DESCRIBE "{schema}"."{tbl}"').fetchall()
            col_lines = []
            pks = CORE_PKS.get(tbl, []) if schema == "core" else []
            for cname, ctype, null_flag, key_flag, _, _ in cols:
                pg_type = DUCK_TO_PG.get(ctype.upper(), "TEXT")
                nn = " NOT NULL" if (null_flag == "NO" or cname in pks) else ""
                col_lines.append(f'    "{cname}" {pg_type}{nn}')
            if pks:
                pk_sql = ", ".join(f'"{k}"' for k in pks)
                col_lines.append(f"    PRIMARY KEY ({pk_sql})")
            elif schema == "ops" and tbl == "supplements_funds":
                col_lines.append('    PRIMARY KEY ("fund_id", "field")')
            elif schema == "ops" and tbl == "supplements_benchmarks":
                col_lines.append('    PRIMARY KEY ("benchmark_code", "date")')
            if schema == "core" and tbl in ENFORCEABLE_FKS:
                for col_fk, ref_t, ref_c in ENFORCEABLE_FKS[tbl]:
                    col_lines.append(f'    FOREIGN KEY ("{col_fk}") REFERENCES {ref_t} ("{ref_c}")')
            lines.append(f'CREATE TABLE {schema}."{tbl}" (')
            lines.append(",\n".join(col_lines))
            lines.append(");")
            lines.append("")

    lines.append("-- ==================== INDEXES ====================")
    lines.append("")
    for idx_name, tbl_ref, cols in CORE_INDEXES:
        c_sql = ", ".join(f'"{c}"' for c in cols)
        lines.append(f"CREATE INDEX {idx_name} ON {tbl_ref} ({c_sql});")
    lines.append("")

    lines.append("-- ==================== VIEWS (PostgreSQL-portable) ====================")
    lines.append("-- Views defined in pipeline/07_views.py: views.company_panel, views.position_panel, views.benchmark_series")
    lines.append("")

    out_path = str(Path(out_dir) / "schema.sql")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return out_path


def write_datapackage_json(con: duckdb.DuckDBPyConnection, out_dir: str, raw_summary: dict[str, Any]) -> str:
    out = Path(out_dir)
    resource_map = [
        ("companies.csv", "core", "companies", ["company_id"]),
        ("rounds.csv", "core", "rounds", ["round_id"]),
        ("round_investors.csv", "core", "round_investors", ["round_investor_id"]),
        ("listings.csv", "core", "listings", ["listing_id"]),
        ("post_ipo.csv", "core", "post_ipo", ["listing_id", "horizon_code"]),
        ("deals.csv", "core", "deals", ["deal_id"]),
        ("firms.csv", "core", "firms", ["firm_id"]),
        ("funds.csv", "core", "funds", ["fund_id"]),
        ("positions.csv", "core", "positions", ["rel_id"]),
        ("company_panel.csv", "views", "company_panel", ["company_id"]),
        ("position_panel.csv", "views", "position_panel", ["rel_id"]),
        ("benchmark_series.csv", "views", "benchmark_series", ["benchmark_code", "date"]),
        ("conflicts.csv", "ops", "conflicts", None),
        ("gaps.csv", "ops", "gaps", None),
        ("orphans.csv", "ops", "orphans", None),
        ("overrides.csv", "ops", "overrides", None),
        ("supplements_funds.csv", "ops", "supplements_funds", ["fund_id", "field"]),
        ("supplements_benchmarks.csv", "ops", "supplements_benchmarks", ["benchmark_code", "date"]),
        ("supplements_firms.csv", "ops", "supplements_firms", ["firm_id"]),
        ("supplements_positions.csv", "ops", "supplements_positions", ["rel_id"]),
    ]

    resources = []
    for fname, schema, tbl, pk in resource_map:
        fpath = out / fname
        if not fpath.exists():
            continue
        raw_bytes = fpath.read_bytes()
        sha = hashlib.sha256(raw_bytes).hexdigest()
        nrows = con.execute(f'SELECT COUNT(*) FROM "{schema}"."{tbl}"').fetchone()[0]
        fields = []
        for cname, ctype, _, _, _, _ in con.execute(f'DESCRIBE "{schema}"."{tbl}"').fetchall():
            fields.append({"name": cname, "type": DUCK_TO_FRICTIONLESS.get(ctype.upper(), "string")})
        res_obj: dict[str, Any] = {
            "name": tbl,
            "path": fname,
            "profile": "tabular-data-resource",
            "format": "csv",
            "mediatype": "text/csv",
            "encoding": "utf-8",
            "bytes": len(raw_bytes),
            "hash": f"sha256:{sha}",
            "rows": nrows,
            "schema": {"fields": fields},
        }
        if pk:
            res_obj["schema"]["primaryKey"] = pk if len(pk) > 1 else pk[0]
        resources.append(res_obj)

    pkg = {
        "profile": "tabular-data-package",
        "name": "five-export-investment-performance-db",
        "title": "Five-Export Investment-Performance Database",
        "version": BUILD_DATE,
        "created": BUILD_DATE,
        "sources": [
            {"title": info["name"], "prefix": p, "version": info["version"], "as_of": info["as_of"]}
            for p, info in sorted(raw_summary["exports"].items())
        ] + [
            {"title": "vc-value Reference Supplements", "prefix": "sup_vcv", "version": "v1.1.0", "path": "https://github.com/dan-g-odin/vc-value"}
        ],
        "resources": resources,
    }
    out_path = str(out / "datapackage.json")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(pkg, f, indent=2)
        f.write("\n")
    return out_path


def write_candidate_overrides_md(con: duckdb.DuckDBPyConnection, out_dir: str) -> str:
    lines = [
        f"# Candidate Overrides & Verification Queue ({BUILD_DATE})",
        "",
        "Read-only audit of date-ordering violations, blank position exit_refs, and Section 10 known traps. **Only primary-filing-verified overrides (3 rows in ops.overrides / overrides.csv) have been applied**; all remaining open items require primary-filing verification before entering ops.overrides.",
        "",
        "## 1. Date-Ordering Violations (23 rows in conflicts.csv)",
        "",
        "### High-Confidence Typo / Upstream Bug (Verify in Primary Filing First)",
        "- **nio-inc::A4** (core.rounds): **VERIFIED & OVERRIDDEN** (0215-05-06 -> 2015-05-06) via NIO 424B4 (acc 0001193125-18-271849, Note F-29: 'In March and May 2015, the Company issued 130,000,000 shares of Series A-2 convertible redeemable preferred shares').",
        "- **ixl-enterprises-inc::B** (core.rounds): **VERIFIED ACCURATE (NO OVERRIDE)** via iXL 424B1 (acc 0000940180-99-000630): 'the issuance of the CFN Series B Convertible Preferred Stock is expected to occur on the earlier of the closing of this offering or August 31, 1999'. Date is the concurrent/outside closing date in the prospectus.",
        "",
        "### Incorporation Year vs. Operating Predecessor (Not Errors Where founded_basis = 'i')",
        "- **genetron** (core.companies): founded_year = 2018 with founded_basis = 'i' (Cayman holding-company incorporation) vs first round 2015-07-17. Expected behavior; no override needed unless founding year is preferred.",
        "",
        "### Remaining 20 founded_year > first_round_year Rows (Prospectus Check Needed)",
        "",
        "| Company ID | founded_year | founded_basis | Earliest Round close_date | Source Export |",
        "|---|---:|---|---|---|",
    ]
    date_rows = con.execute("""
        SELECT c.entity_key, c.value_a, COALESCE(co.founded_basis, ''), c.value_b, COALESCE(co.src_export, '')
        FROM ops.conflicts c
        LEFT JOIN core.companies co ON c.entity_key = co.company_id
        WHERE c.conflict_type = 'date_order_founded_after_first_round'
          AND c.entity_key NOT IN ('nio-inc', 'genetron')
        ORDER BY c.entity_key
    """).fetchall()
    for cid, fy, fb, frd, src in date_rows:
        lines.append(f"| {cid} | {fy} | {fb} | {frd} | {src} |")

    lines += [
        "",
        "## 2. Four Blank exit_ref Rows in core.positions",
        "",
        "All 4 rows trace cleanly to companies marked status = 'S' (screened) in raw.vc__companies and present in raw.ma__screened (intentionally excluded from ma__deals):",
        "",
        "| rel_id | firm_id | company_id | ma__screened deal_id | Acquirer | Screen Reason | Recommendation |",
        "|---|---|---|---|---|---|---|",
        "| R03197 | kaszek | restorando | 2019-restorando | TheFork (Tripadvisor) | us_vc_to_confirm | Leave unlinked unless promoted from ma__screened to ma__deals |",
        "| R05322 | nea | drive-ai | 2019-drive-ai | Apple | asset_sale | Leave unlinked (screened asset sale, not a whole-company acquisition) |",
        "| R05323 | northern-light | drive-ai | 2019-drive-ai | Apple | asset_sale | Leave unlinked (screened asset sale) |",
        "| R05324 | ggv-capital | drive-ai | 2019-drive-ai | Apple | asset_sale | Leave unlinked (screened asset sale) |",
        "",
        "## 3. Section 10 Known Traps Status (ipo v3.2, post v12.7, fr v1.79, vc v2.7)",
        "",
        "| Company / Trap | Current Assembled Values | Status & Next Action |",
        "|---|---|---|",
        "| **RLX (RLX@2021)** | fr__company_totals = $0.005m (depth=F, 8 rounds sum $0.005m); ipo__profile = $72.0m; Section 10 note = $449m | **OPEN (High Priority):** fr__rounds appears to record nominal par value ($0.005m). Verify F-1 capitalization table before overriding. |",
        "| **Oscar Health (OSCR@2021)** | fr__company_totals = $65.22m (depth=F) vs SUM(fr__rounds) = $1,000.22m vs ipo__profile = $1,600.0m | **OPEN (High Priority):** Upstream aggregation mismatch in fr__company_totals plus reverse-split (1-for-3) verification needed on early round prices. |",
        "| **Vaxxinity (VAXX@2021)** | fr__company_totals = $338.85m (depth=F) vs ipo__profile = $27.0m (Section 10 note = $231m) | **OPEN:** >20% conflict logged in conflicts.csv; verify against S-1. |",
        "| **Oddity (ODD@2023)** | fr__company_totals = $130.0m (depth=P) vs ipo__profile = $12.3m (Section 10 note = $45m) | **OPEN:** >20% conflict logged; complete fr round history from F-1. |",
        "| **Klarna (KLAR@2025)** | Overridden: shares_out_m 717.855065 -> 377.255045; equity_value_usd_m 28714.203 -> 15090.202 | **VERIFIED & OVERRIDDEN** via Klarna 424B4 (acc 0002003292-25-000052): 377,255,045 economic ordinary shares; 340,600,020 Class B shares 'will have no dividend or other effective economic rights'. |",
        "| **Metsera (MTSR@2025)** | fr = $648.3m vs ipo = $536.0m; conversion_ratio = 0.425582 | **VERIFIED IN 424B4** (acc 0001193125-25-018405): 'one-for-2.349723 reverse stock split... effected on January 27, 2025' (1/2.349723 = 0.425582, matches fr__series_terms). |",
        "| **Lufax (LU@2020)** | Now in core.listings (ipo v3.2): offer = $13.50, equity_value = $32,914.97m, split_factor_f = 0.25000147, s = 0.018889 | **RESOLVED UPSTREAM:** Key matched in ipo v3.2 and Check 5 passes within 1%. |",
    ]
    out_path = str(Path(out_dir) / "candidate_overrides.md")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return out_path
