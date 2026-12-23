"""Step 08c (runs after core tables, before views/ops/checks): Apply verified Section 7 overrides deterministically."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import duckdb

from common import INPUTS_DIR

DEFAULT_OVERRIDES_CSV = str(INPUTS_DIR / "overrides_source.csv")

PK_BY_TABLE = {
    "core.companies": "company_id",
    "core.listings": "listing_id",
    "core.deals": "deal_id",
    "core.rounds": "round_id",
    "core.round_investors": "round_investor_id",
    "core.firms": "firm_id",
    "core.funds": "fund_id",
    "core.positions": "rel_id",
}


def _vals_equal(cur: Any, target: str) -> bool:
    if cur is None:
        return target == ""
    s_cur = str(cur).strip()
    if s_cur == target.strip():
        return True
    try:
        return abs(float(s_cur) - float(target)) <= 1e-6
    except ValueError:
        return False


def apply_overrides(con: duckdb.DuckDBPyConnection, overrides_path: str = DEFAULT_OVERRIDES_CSV) -> dict[str, Any]:
    con.execute("DROP TABLE IF EXISTS ops.overrides;")
    con.execute("""
        CREATE TABLE ops.overrides (
            table_name VARCHAR,
            key_value VARCHAR,
            column_name VARCHAR,
            old_value VARCHAR,
            new_value VARCHAR,
            reason VARCHAR,
            evidence_url VARCHAR,
            entered_by VARCHAR,
            date VARCHAR,
            status VARCHAR
        );
    """)

    summary: dict[str, Any] = {"applied": 0, "adopted_upstream": 0, "conflicts": [], "records": []}
    p = Path(overrides_path)
    if not p.exists():
        return summary

    with open(p, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    listing_eq_changed = False

    for r in rows:
        tname = r["table_name"].strip()
        kval = r["key_value"].strip()
        cname = r["column_name"].strip()
        old_v = r["old_value"].strip()
        new_v = r["new_value"].strip()
        reason = r["reason"].strip()
        ev_url = r["evidence_url"].strip()
        entered_by = r["entered_by"].strip()
        dt = r["date"].strip()
        status = r["status"].strip() or "active"

        pk_col = PK_BY_TABLE.get(tname)
        if not pk_col:
            raise RuntimeError(f"Unsupported override table: {tname}")

        cur_row = con.execute(
            f'SELECT "{cname}" FROM {tname} WHERE "{pk_col}" = ?', [kval]
        ).fetchone()
        if cur_row is None:
            status = "key_not_found"
            summary["conflicts"].append((tname, kval, cname, old_v, new_v, "key_not_found"))
        else:
            cur_val = cur_row[0]
            if _vals_equal(cur_val, new_v):
                status = "adopted_upstream"
                summary["adopted_upstream"] += 1
            elif _vals_equal(cur_val, old_v):
                # Apply cleanly with type-safe cast
                col_type = con.execute(
                    f"SELECT data_type FROM information_schema.columns WHERE table_schema || '.' || table_name = ? AND column_name = ?",
                    [tname, cname],
                ).fetchone()[0].upper()
                cast_val: Any = new_v
                if "DOUBLE" in col_type or "FLOAT" in col_type:
                    cast_val = float(new_v)
                elif "INT" in col_type:
                    cast_val = int(new_v)
                con.execute(
                    f'UPDATE {tname} SET "{cname}" = ? WHERE "{pk_col}" = ?',
                    [cast_val, kval],
                )
                status = "active"
                summary["applied"] += 1
                if tname == "core.listings" and cname == "equity_value_usd_m":
                    listing_eq_changed = True
                if tname == "core.companies" and cname == "private_capital_usd_m":
                    con.execute(
                        "UPDATE core.companies SET private_capital_src = 'override' WHERE company_id = ?",
                        [kval],
                    )
            else:
                status = "conflict_upstream_changed"
                summary["conflicts"].append((tname, kval, cname, old_v, str(cur_val), "upstream_differs_from_old_and_new"))

        con.execute(
            "INSERT INTO ops.overrides VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [tname, kval, cname, old_v, new_v, reason, ev_url, entered_by, dt, status],
        )
        summary["records"].append({"table": tname, "key": kval, "column": cname, "old": old_v, "new": new_v, "status": status})

    # Recompute dependent computed columns in core.post_ipo and core.positions if a listing's equity_value_usd_m was overridden
    if listing_eq_changed:
        con.execute("""
            UPDATE core.post_ipo AS p
            SET computed_market_value_usd_m = ROUND(l.equity_value_usd_m * p.stock_multiple_s, 4)
            FROM core.listings l
            WHERE p.listing_id = l.listing_id
              AND p.stock_multiple_s IS NOT NULL
              AND l.equity_value_usd_m IS NOT NULL;
        """)
        con.execute("""
            UPDATE core.positions AS pos
            SET
                computed_hold_exit_usd_m = ROUND((pos.stake_pct / 100.0) * l.equity_value_usd_m, 4),
                computed_hold_y2_usd_m = CASE WHEN py2.stock_multiple_s IS NOT NULL THEN ROUND((pos.stake_pct / 100.0) * l.equity_value_usd_m * py2.stock_multiple_s, 4) ELSE NULL END,
                computed_hold_end_usd_m = CASE WHEN pend.stock_multiple_s IS NOT NULL THEN ROUND((pos.stake_pct / 100.0) * l.equity_value_usd_m * pend.stock_multiple_s, 4) ELSE NULL END
            FROM core.listings l
            LEFT JOIN core.post_ipo py2 ON l.listing_id = py2.listing_id AND py2.horizon_code = 'y2'
            LEFT JOIN core.post_ipo pend ON l.listing_id = pend.listing_id AND pend.horizon_code = 'end'
            WHERE pos.exit_ref = l.listing_id
              AND pos.proceeds_usd_m IS NULL
              AND pos.stake_pct IS NOT NULL
              AND pos.stake_basis IN ('a', 'l')
              AND l.equity_value_usd_m IS NOT NULL;
        """)

    return summary
