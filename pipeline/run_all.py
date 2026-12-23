#!/usr/bin/env python3
"""Master orchestrator for the five-export investment-performance database build."""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

import duckdb

PIPELINE_DIR = str(Path(__file__).resolve().parent)
if PIPELINE_DIR not in sys.path:
    sys.path.insert(0, PIPELINE_DIR)

from common import DB_FILENAME, DEFAULT_OUT_DIR, DEFAULT_RAW_DIR

m01 = importlib.import_module("01_load_raw")
m01b = importlib.import_module("01b_version_diff")
m01c = importlib.import_module("01c_load_supplements")
m02 = importlib.import_module("02_core_companies")
m03 = importlib.import_module("03_core_listings_post")
m04 = importlib.import_module("04_core_deals")
m05 = importlib.import_module("05_core_rounds")
m06 = importlib.import_module("06_core_vc")
m07 = importlib.import_module("07_views")
m08 = importlib.import_module("08_ops_and_docs")
m08b = importlib.import_module("08b_schema_and_datapackage")
m08c = importlib.import_module("08c_apply_overrides")
m09 = importlib.import_module("09_checks")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build five-export investment-performance database")
    parser.add_argument("--raw-dir", default=DEFAULT_RAW_DIR)
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    parser.add_argument("--skip-repro", action="store_true")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = out_dir / DB_FILENAME
    if db_path.exists():
        db_path.unlink()

    con = duckdb.connect(str(db_path))
    try:
        raw_summary = m01.load_raw(con, args.raw_dir)
        version_diff = m01b.compute_version_diffs(con, raw_summary)
        sup_summary = m01c.load_supplements(con)
        n_comp = m02.build_companies(con)
        n_list = m03.build_listings(con)
        n_post = m03.build_post_ipo(con)
        n_deal = m04.build_deals(con)
        n_rnd, n_ri = m05.build_rounds(con)
        n_firm, n_fund, n_pos = m06.build_vc(con)
        ov_summary = m08c.apply_overrides(con)
        n_cp, n_pp = m07.build_views(con)
        counts = m08.build_ops_and_export(con, str(out_dir), raw_summary, version_diff=version_diff)
        m08b.write_schema_sql(con, str(out_dir))
        m08b.write_datapackage_json(con, str(out_dir), raw_summary)
        m08b.write_candidate_overrides_md(con, str(out_dir))
        check_results = m09.run_checks(con, str(out_dir), raw_summary, counts, args.raw_dir, skip_repro=args.skip_repro)

        summary = {
            "db_path": str(db_path),
            "core_counts": {
                "companies": n_comp, "listings": n_list, "post_ipo": n_post,
                "deals": n_deal, "rounds": n_rnd, "round_investors": n_ri,
                "firms": n_firm, "funds": n_fund, "positions": n_pos,
            },
            "view_counts": {"company_panel": n_cp, "position_panel": n_pp},
            "csv_counts": counts,
            "version_diff": version_diff,
            "supplements": sup_summary,
            "overrides": ov_summary,
            "checks": check_results,
        }
        if not args.skip_repro:
            with open(out_dir / "build_summary.json", "w", encoding="utf-8") as f:
                json.dump(summary, f, indent=2, default=str)
        print(json.dumps(summary, indent=2, default=str))
    finally:
        con.close()


if __name__ == "__main__":
    main()
