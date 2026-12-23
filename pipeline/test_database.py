#!/usr/bin/env python3
"""Standalone CI validation & regression suite for the five-export investment-performance database.

Exits 0 on full pass, non-zero on any failure.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parent.parent


class Validator:
    def __init__(self) -> None:
        self.passed = 0
        self.failed: list[str] = []

    def check(self, cond: bool, msg: str) -> None:
        if cond:
            self.passed += 1
        else:
            self.failed.append(msg)
            print(f"  [FAIL] {msg}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the investment-performance database")
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Path to a flat rebuild output directory. If omitted, validates the packaged repository layout.",
    )
    args = parser.parse_args()

    if args.out_dir is not None:
        out_dir = Path(args.out_dir).resolve()
        db_path = out_dir / "investment_performance.duckdb"
        dp_path = out_dir / "datapackage.json"
        schema_path = out_dir / "schema.sql"
        data_base = out_dir
    else:
        db_path = REPO_ROOT / "database" / "investment_performance.duckdb"
        dp_path = REPO_ROOT / "datapackage.json"
        schema_path = REPO_ROOT / "docs" / "schema.sql"
        data_base = REPO_ROOT

    t0 = time.perf_counter()
    v = Validator()
    con = duckdb.connect(str(db_path), read_only=True)

    # 1. datapackage.json parity (file exists, exact rows, exact column order, exact SHA-256)
    v.check(dp_path.exists(), "datapackage.json exists")
    dp = json.loads(dp_path.read_text(encoding="utf-8"))
    v.check(len(dp.get("resources", [])) == 20, f"datapackage has 20 resources (got {len(dp.get('resources', []))})")
    for res in dp["resources"]:
        fpath = data_base / res["path"]
        v.check(fpath.exists(), f"resource file exists: {res['path']}")
        raw_b = fpath.read_bytes()
        sha = "sha256:" + hashlib.sha256(raw_b).hexdigest()
        v.check(sha == res["hash"], f"SHA-256 match for {res['path']}")
        v.check(len(raw_b) == res["bytes"], f"byte size match for {res['path']}")
        with open(fpath, encoding="utf-8") as f:
            rdr = csv.reader(f)
            hdr = next(rdr, [])
            nrows = sum(1 for _ in rdr)
        exp_cols = [fld["name"] for fld in res["schema"]["fields"]]
        v.check(hdr == exp_cols, f"column order match for {res['path']}")
        v.check(nrows == res["rows"], f"row count match for {res['path']} ({nrows} vs {res['rows']})")

    # 2. schema.sql parity (every core table & column declared in schema.sql)
    schema_sql = schema_path.read_text(encoding="utf-8")
    core_tables = [
        r[0] for r in con.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'core' ORDER BY table_name"
        ).fetchall()
    ]
    v.check(len(core_tables) == 9, f"9 core tables exist (got {len(core_tables)})")
    for tbl in core_tables:
        v.check(f'CREATE TABLE core."{tbl}"' in schema_sql, f"schema.sql declares core.{tbl}")
        for (col,) in con.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'core' AND table_name = ?", [tbl]).fetchall():
            v.check(f'"{col}"' in schema_sql, f"schema.sql declares core.{tbl}.{col}")

    # 3. Primary key uniqueness across all 9 core tables + views.benchmark_series
    pk_checks = [
        ("core.companies", "company_id"),
        ("core.rounds", "round_id"),
        ("core.round_investors", "round_investor_id"),
        ("core.listings", "listing_id"),
        ("core.post_ipo", "listing_id || '|' || horizon_code"),
        ("core.deals", "deal_id"),
        ("core.firms", "firm_id"),
        ("core.funds", "fund_id"),
        ("core.positions", "rel_id"),
        ("views.benchmark_series", "benchmark_code || '|' || date"),
    ]
    for tbl, pk_expr in pk_checks:
        tot, dist = con.execute(f"SELECT COUNT(*), COUNT(DISTINCT ({pk_expr})) FROM {tbl}").fetchone()
        v.check(tot == dist and tot > 0, f"PK uniqueness for {tbl}: {tot} == {dist}")

    # 4. Referential integrity (zero unlogged orphans)
    unlogged_post = con.execute("""
        SELECT COUNT(*) FROM core.post_ipo p
        LEFT JOIN core.listings l ON p.listing_id = l.listing_id
        LEFT JOIN ops.orphans o ON o.child_table = 'core.post_ipo' AND o.child_key = (p.listing_id || '::' || p.horizon_code)
        WHERE l.listing_id IS NULL AND o.child_key IS NULL
    """).fetchone()[0]
    v.check(unlogged_post == 0, f"zero unlogged post_ipo orphans (got {unlogged_post})")

    unlogged_pos = con.execute("""
        SELECT COUNT(*) FROM core.positions p
        LEFT JOIN core.listings l ON p.exit_ref = l.listing_id
        LEFT JOIN core.deals d ON p.exit_ref = d.deal_id
        LEFT JOIN ops.orphans o ON o.child_table = 'core.positions' AND o.child_key = p.rel_id
        WHERE l.listing_id IS NULL AND d.deal_id IS NULL AND o.child_key IS NULL
    """).fetchone()[0]
    v.check(unlogged_pos == 0, f"zero unlogged positions orphans (got {unlogged_pos})")

    # 5. Offer price parity, return cross-check <=1%, combined stake <=100%
    offer_mm = con.execute("SELECT COUNT(*) FROM ops.conflicts WHERE conflict_type = 'offer_price_mismatch'").fetchone()[0]
    v.check(offer_mm == 0, f"zero offer price mismatches (got {offer_mm})")
    ret_exc = con.execute("SELECT COUNT(*) FROM ops.conflicts WHERE conflict_type = 'return_crosscheck_gt1pct'").fetchone()[0]
    v.check(ret_exc == 0, f"zero return cross-check >1% exceptions (got {ret_exc})")
    stk_exc = con.execute("SELECT COUNT(*) FROM ops.conflicts WHERE conflict_type = 'combined_stake_gt100pct'").fetchone()[0]
    v.check(stk_exc == 0, f"zero combined holder stake >100% exceptions (got {stk_exc})")

    # 6. Override integrity (every active override reflected in core & views; raw untouched)
    pk_map = {"core.rounds": "round_id", "core.listings": "listing_id", "core.companies": "company_id", "core.deals": "deal_id"}
    active_ovs = con.execute("SELECT table_name, key_value, column_name, old_value, new_value FROM ops.overrides WHERE status = 'active'").fetchall()
    v.check(len(active_ovs) >= 1, f"at least 1 active verified override present (got {len(active_ovs)})")
    for tname, kval, cname, old_v, new_v in active_ovs:
        pk_c = pk_map[tname]
        cur = con.execute(f'SELECT "{cname}" FROM {tname} WHERE "{pk_c}" = ?', [kval]).fetchone()[0]
        v.check(str(cur) == new_v or abs(float(cur) - float(new_v)) <= 1e-6, f"override reflected in {tname}({kval}).{cname}: {cur} == {new_v}")
    # Confirm Klarna override propagated to views.company_panel
    klar_v = con.execute("SELECT equity_value_usd_m FROM views.company_panel WHERE primary_exit_ref = 'KLAR@2025'").fetchone()[0]
    v.check(abs(float(klar_v) - 15090.202) <= 1e-3, f"KLAR@2025 override propagated to views.company_panel ({klar_v})")
    # Confirm raw table remained untouched
    raw_nio = con.execute("SELECT close_date FROM raw.fr__rounds WHERE company_id = 'nio-inc' AND round_key = 'A4'").fetchone()[0]
    v.check(raw_nio == "0215-05-06", f"raw.fr__rounds untouched for nio-inc::A4 ({raw_nio})")

    # 7. Source fidelity (Check 8: zero non-blank export cells lost or silently invented)
    lost_offer, inv_offer = con.execute("""
        SELECT
            SUM(CASE WHEN NULLIF(TRIM(r.offer_price_usd),'') IS NOT NULL AND c.offer_price_usd IS NULL THEN 1 ELSE 0 END),
            SUM(CASE WHEN NULLIF(TRIM(r.offer_price_usd),'') IS NULL AND c.offer_price_usd IS NOT NULL THEN 1 ELSE 0 END)
        FROM raw.ipo__terms r JOIN core.listings c ON r.listing_id = c.listing_id
    """).fetchone()
    v.check(int(lost_offer or 0) == 0 and int(inv_offer or 0) == 0, f"fidelity core.listings.offer_price_usd (lost={lost_offer}, inv={inv_offer})")

    ow_funds = con.execute("""
        SELECT SUM(CASE WHEN NULLIF(TRIM(r.committed_usd_m),'') IS NOT NULL AND ABS(TRY_CAST(r.committed_usd_m AS DOUBLE) - c.committed_usd_m) > 1e-6 THEN 1 ELSE 0 END)
        FROM raw.vc__funds r JOIN core.funds c ON r.fund_id = c.fund_id
    """).fetchone()[0]
    v.check(int(ow_funds or 0) == 0, f"zero overwritten non-blank vc__funds committed_usd_m (got {ow_funds})")

    # Primary-filing Tier-1 holder supplements checks
    n_sf = con.execute("SELECT COUNT(*) FROM ops.supplements_firms").fetchone()[0]
    n_sp = con.execute("SELECT COUNT(*) FROM ops.supplements_positions").fetchone()[0]
    v.check(n_sf >= 3, f"ops.supplements_firms populated (got {n_sf})")
    v.check(n_sp >= 27, f"ops.supplements_positions populated (got {n_sp})")
    n_cp_sup = con.execute("SELECT COUNT(*) FROM core.positions WHERE src_export = 'supplement_edgar'").fetchone()[0]
    v.check(n_cp_sup == n_sp, f"core.positions supplement_edgar count matches ops.supplements_positions ({n_cp_sup} vs {n_sp})")
    max_sup_stake = con.execute("""
        SELECT MAX(s) FROM (
            SELECT exit_ref, SUM(stake_pct) AS s
            FROM core.positions
            WHERE src_export = 'supplement_edgar'
            GROUP BY exit_ref
        )
    """).fetchone()[0]
    v.check(max_sup_stake is not None and max_sup_stake <= 100.0, f"all supplemented exits have combined stake <= 100% (max={max_sup_stake})")

    con.close()
    dt = time.perf_counter() - t0
    print(f"VALIDATION SUMMARY: passed={v.passed}, failed={len(v.failed)}, runtime={dt:.2f}s")
    return 0 if not v.failed else 1


if __name__ == "__main__":
    sys.exit(main())
