"""Step 01c: Load untouched vc-value v1.1.0 reference supplements into raw & ops.supplements_*."""
from __future__ import annotations

import csv
import os
from collections import Counter
from pathlib import Path
from typing import Any

import duckdb

from common import BUILD_DATE, INPUTS_DIR

DEFAULT_SUP_DIR = str(INPUTS_DIR / "vc-value-v1.1.0")
SUP_SOURCE = "github:dan-g-odin/vc-value@v1.1.0"


def load_supplements(con: duckdb.DuckDBPyConnection, sup_dir: str = DEFAULT_SUP_DIR) -> dict[str, Any]:
    sdir = Path(sup_dir)
    fg_path = sdir / "fund_generations.csv"
    fv_path = sdir / "fund_vehicles.csv"
    bp_path = sdir / "benchmark_prices.csv"

    # Load raw supplement CSVs verbatim into raw.sup_vcv__*
    for tbl, p in [
        ("sup_vcv__fund_generations", fg_path),
        ("sup_vcv__fund_vehicles", fv_path),
        ("sup_vcv__benchmark_prices", bp_path),
    ]:
        con.execute(f'DROP TABLE IF EXISTS raw."{tbl}";')
        sql_p = str(p).replace("'", "''")
        con.execute(f"""
            CREATE TABLE raw."{tbl}" AS
            SELECT *, 'v1.1.0'::VARCHAR AS _export_version, '{BUILD_DATE}'::VARCHAR AS _as_of,
                   ROW_NUMBER() OVER ()::INTEGER AS _row_no
            FROM read_csv('{sql_p}', header=true, all_varchar=true, nullstr='', strict_mode=false);
        """)

    # 1. Build ops.supplements_funds (fund_id, field, value, source, access_date, method, confidence)
    con.execute("DROP TABLE IF EXISTS ops.supplements_funds;")
    con.execute("""
        CREATE TABLE ops.supplements_funds (
            fund_id VARCHAR NOT NULL,
            field VARCHAR NOT NULL,
            value VARCHAR NOT NULL,
            source VARCHAR NOT NULL,
            access_date VARCHAR NOT NULL,
            method VARCHAR NOT NULL,
            confidence VARCHAR,
            PRIMARY KEY (fund_id, field)
        );
    """)

    with open(fg_path, encoding="utf-8-sig") as f:
        fg_rows = {r["generation_id"]: r for r in csv.DictReader(f) if r.get("generation_id")}
    with open(fv_path, encoding="utf-8-sig") as f:
        fv_rows = list(csv.DictReader(f))

    # Derive deterministic majority strategy per generation_id from fund_vehicles
    strat_counts: dict[str, Counter[str]] = {}
    for r in fv_rows:
        gid = (r.get("generation_id") or "").strip()
        st = (r.get("strategy") or "").strip()
        if gid and st:
            strat_counts.setdefault(gid, Counter())[st] += 1
    gen_strategy = {
        gid: sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        for gid, cnt in strat_counts.items()
    }

    vc_funds = {
        r[0]: {"firm_id": r[1], "vintage": r[2], "committed_usd_m": r[3], "strategy": r[4]}
        for r in con.execute("""
            SELECT fund_id,
                   NULLIF(TRIM(firm_id), ''),
                   NULLIF(TRIM(vintage), ''),
                   NULLIF(TRIM(committed_usd_m), ''),
                   NULLIF(TRIM(strategy), '')
            FROM raw.vc__funds
        """).fetchall()
    }
    vc_firms = {r[0] for r in con.execute("SELECT firm_id FROM raw.vc__firms").fetchall()}

    fund_sup_records: list[tuple[str, str, str, str, str, str, str]] = []
    filled_committed = 0
    filled_strategy = 0
    filled_vintage = 0
    new_funds_added = 0

    for gid in sorted(fg_rows.keys()):
        r = fg_rows[gid]
        conf = (r.get("size_confidence") or "MED").strip()
        v_str = (r.get("vintage") or "").strip()
        c_str = (r.get("committed_usd_m") or "").strip()
        s_str = gen_strategy.get(gid, "")
        lbl = (r.get("generation_label") or "").strip()
        fid_firm = (r.get("firm_id") or "").strip()

        if gid in vc_funds:
            existing = vc_funds[gid]
            if not existing["vintage"] and v_str:
                fund_sup_records.append((gid, "vintage", v_str, f"{SUP_SOURCE}:fund_generations.csv", BUILD_DATE, "exact_fund_id_fill_blank", conf))
                filled_vintage += 1
            if not existing["committed_usd_m"] and c_str:
                fund_sup_records.append((gid, "committed_usd_m", c_str, f"{SUP_SOURCE}:fund_generations.csv", BUILD_DATE, "exact_fund_id_fill_blank", conf))
                filled_committed += 1
            if not existing["strategy"] and s_str:
                fund_sup_records.append((gid, "strategy", s_str, f"{SUP_SOURCE}:fund_vehicles.csv", BUILD_DATE, "exact_fund_id_vehicle_majority", conf))
                filled_strategy += 1
        elif fid_firm in vc_firms:
            new_funds_added += 1
            fund_sup_records.append((gid, "firm_id", fid_firm, f"{SUP_SOURCE}:fund_generations.csv", BUILD_DATE, "new_fund_for_core_firm", "HIGH"))
            if lbl:
                fund_sup_records.append((gid, "fund_name", lbl, f"{SUP_SOURCE}:fund_generations.csv", BUILD_DATE, "new_fund_for_core_firm", "HIGH"))
            if v_str:
                fund_sup_records.append((gid, "vintage", v_str, f"{SUP_SOURCE}:fund_generations.csv", BUILD_DATE, "new_fund_for_core_firm", conf))
            if c_str:
                fund_sup_records.append((gid, "committed_usd_m", c_str, f"{SUP_SOURCE}:fund_generations.csv", BUILD_DATE, "new_fund_for_core_firm", conf))
            if s_str:
                fund_sup_records.append((gid, "strategy", s_str, f"{SUP_SOURCE}:fund_vehicles.csv", BUILD_DATE, "new_fund_for_core_firm", conf))

    if fund_sup_records:
        con.executemany(
            "INSERT INTO ops.supplements_funds VALUES (?, ?, ?, ?, ?, ?, ?)",
            fund_sup_records,
        )

    # 2. Build ops.supplements_benchmarks strictly deduplicated against raw.post__benchmarks
    con.execute("DROP TABLE IF EXISTS ops.supplements_benchmarks;")
    con.execute("""
        CREATE TABLE ops.supplements_benchmarks (
            benchmark_code VARCHAR NOT NULL,
            date VARCHAR NOT NULL,
            value DOUBLE NOT NULL,
            source VARCHAR NOT NULL,
            access_date VARCHAR NOT NULL,
            method VARCHAR NOT NULL,
            confidence VARCHAR,
            PRIMARY KEY (benchmark_code, date)
        );
    """)

    # Collect populated (benchmark_code, date) keys in raw.post__benchmarks
    existing_bm: set[tuple[str, str]] = set()
    for dt, qqq, ndx, iwm, xbi in con.execute("SELECT date, qqq, ndx, iwm, xbi FROM raw.post__benchmarks").fetchall():
        if qqq is not None and str(qqq).strip() != "":
            existing_bm.add(("QQQ", dt))
        if ndx is not None and str(ndx).strip() != "":
            existing_bm.add(("NDX", dt))
        if iwm is not None and str(iwm).strip() != "":
            existing_bm.add(("IWM", dt))
        if xbi is not None and str(xbi).strip() != "":
            existing_bm.add(("XBI", dt))

    with open(bp_path, encoding="utf-8-sig") as f:
        bp_rows = list(csv.DictReader(f))

    bm_inserted: dict[tuple[str, str], tuple[str, str, float, str, str, str, str]] = {}
    bm_skipped_overlap = 0
    for r in bp_rows:
        sid = (r.get("series_id") or "").strip()
        dt = (r.get("date") or "").strip()
        cl = (r.get("close") or "").strip()
        src = (r.get("source") or "").strip()
        if not dt or not cl:
            continue
        code = "NDX" if sid.startswith("NDX") else ("QQQ" if sid.startswith("QQQ") else sid)
        if (code, dt) in existing_bm:
            bm_skipped_overlap += 1
            continue
        key = (code, dt)
        if key not in bm_inserted:
            bm_inserted[key] = (
                code, dt, float(cl),
                f"{SUP_SOURCE}:benchmark_prices.csv ({sid}; {src})",
                BUILD_DATE,
                "deduplicated_against_post__benchmarks",
                "HIGH",
            )

    bm_list = [bm_inserted[k] for k in sorted(bm_inserted.keys())]
    if bm_list:
        con.executemany(
            "INSERT INTO ops.supplements_benchmarks VALUES (?, ?, ?, ?, ?, ?, ?)",
            bm_list,
        )

    # 3. Build ops.supplements_firms & ops.supplements_positions from primary SEC EDGAR supplement CSVs
    con.execute("DROP TABLE IF EXISTS ops.supplements_firms;")
    con.execute("""
        CREATE TABLE ops.supplements_firms (
            firm_id VARCHAR PRIMARY KEY,
            name VARCHAR NOT NULL,
            holder_type VARCHAR,
            core_venture VARCHAR,
            parent_firm_id VARCHAR,
            type_detail VARCHAR,
            note VARCHAR,
            source VARCHAR NOT NULL,
            access_date VARCHAR NOT NULL,
            confidence VARCHAR
        );
    """)
    sf_path = INPUTS_DIR / "supplements_firms_source.csv"
    n_sup_firms = 0
    if sf_path.exists():
        with open(sf_path, encoding="utf-8-sig") as f:
            sf_rows = list(csv.DictReader(f))
        if sf_rows:
            con.executemany(
                "INSERT INTO ops.supplements_firms VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        r["firm_id"].strip(), r["name"].strip(),
                        r["holder_type"].strip() or None, r["core_venture"].strip() or None,
                        r["parent_firm_id"].strip() or None, r["type_detail"].strip() or None,
                        r["note"].strip() or None, r["source"].strip(),
                        r["access_date"].strip(), r["confidence"].strip() or None,
                    )
                    for r in sf_rows
                ],
            )
            n_sup_firms = len(sf_rows)

    con.execute("DROP TABLE IF EXISTS ops.supplements_positions;")
    con.execute("""
        CREATE TABLE ops.supplements_positions (
            rel_id VARCHAR PRIMARY KEY,
            firm_id VARCHAR NOT NULL,
            fund_id VARCHAR,
            exit_ref VARCHAR NOT NULL,
            company_id VARCHAR NOT NULL,
            stake_before_pct DOUBLE,
            stake_after_pct DOUBLE,
            stake_basis VARCHAR,
            shares DOUBLE,
            shares_basis VARCHAR,
            proceeds_usd_m DOUBLE,
            holder_as_stated VARCHAR,
            vehicle VARCHAR,
            accession_number VARCHAR NOT NULL,
            evidence_url VARCHAR NOT NULL,
            exact_passage VARCHAR NOT NULL,
            access_date VARCHAR NOT NULL,
            confidence VARCHAR
        );
    """)
    sp_path = INPUTS_DIR / "supplements_positions_source.csv"
    n_sup_pos = 0
    if sp_path.exists():
        with open(sp_path, encoding="utf-8-sig") as f:
            sp_rows = list(csv.DictReader(f))
        if sp_rows:
            con.executemany(
                "INSERT INTO ops.supplements_positions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        r["rel_id"].strip(), r["firm_id"].strip(),
                        r["fund_id"].strip() or None, r["exit_ref"].strip(), r["company_id"].strip(),
                        float(r["stake_before_pct"]) if r["stake_before_pct"].strip() else None,
                        float(r["stake_after_pct"]) if r["stake_after_pct"].strip() else None,
                        r["stake_basis"].strip() or "a",
                        float(r["shares"]) if r["shares"].strip() else None,
                        r["shares_basis"].strip() or None,
                        float(r["proceeds_usd_m"]) if r["proceeds_usd_m"].strip() else None,
                        r["holder_as_stated"].strip() or None,
                        r["vehicle"].strip() or None,
                        r["accession_number"].strip(),
                        r["evidence_url"].strip(),
                        r["exact_passage"].strip(),
                        r["access_date"].strip(),
                        r["confidence"].strip() or "H",
                    )
                    for r in sp_rows
                ],
            )
            n_sup_pos = len(sp_rows)

    return {
        "source": SUP_SOURCE,
        "supplements_firms_rows": n_sup_firms,
        "supplements_positions_rows": n_sup_pos,
        "fund_generations_total": len(fg_rows),
        "exact_matches_vc_funds": len(set(fg_rows.keys()) & set(vc_funds.keys())),
        "filled_vintage": filled_vintage,
        "filled_committed_usd_m": filled_committed,
        "filled_strategy": filled_strategy,
        "new_funds_for_core_firms": new_funds_added,
        "supplements_funds_rows": len(fund_sup_records),
        "benchmark_raw_rows": len(bp_rows),
        "benchmark_skipped_overlap": bm_skipped_overlap,
        "supplements_benchmarks_rows": len(bm_list),
    }
