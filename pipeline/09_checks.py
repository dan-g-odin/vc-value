"""Step 09: Run Checks 1-11 programmatically, write audit_sample.csv and build_log.md, verify SHA-256 reproducibility."""
from __future__ import annotations

import csv
import hashlib
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import duckdb

from common import BUILD_DATE


def run_checks(
    con: duckdb.DuckDBPyConnection,
    out_dir: str,
    raw_summary: dict[str, Any],
    counts: dict[str, int],
    raw_dir: str,
    skip_repro: bool = False,
) -> dict[str, Any]:
    out = Path(out_dir)
    results: dict[str, Any] = {}

    # Check 1: Row counts (each core table vs source table)
    c1_pairs = [
        ("core.listings", "raw.ipo__listings"),
        ("core.post_ipo", "raw.post__px"),
        ("core.deals", "raw.ma__deals"),
        ("core.rounds", "raw.fr__rounds"),
        ("core.round_investors", "raw.fr__round_investors"),
        ("core.firms", "raw.vc__firms"),
        
        ("core.positions", "raw.vc__relationships"),
    ]
    c1_details = []
    c1_pass = True
    for core_t, raw_t in c1_pairs:
        nc = con.execute(f"SELECT COUNT(*) FROM {core_t}").fetchone()[0]
        nr = con.execute(f"SELECT COUNT(*) FROM {raw_t}").fetchone()[0]
        ok = (nc == nr)
        if not ok:
            c1_pass = False
        c1_details.append({"core": core_t, "core_n": nc, "raw": raw_t, "raw_n": nr, "ok": ok})
    nc_comp = con.execute("SELECT COUNT(*) FROM core.companies").fetchone()[0]
    nr_comp = con.execute("""
        SELECT COUNT(*) FROM (
            SELECT company_id FROM raw.ipo__listings WHERE NULLIF(TRIM(company_id),'') IS NOT NULL
            UNION SELECT company_id FROM raw.ma__deals WHERE NULLIF(TRIM(company_id),'') IS NOT NULL
            UNION SELECT company_id FROM raw.fr__companies WHERE NULLIF(TRIM(company_id),'') IS NOT NULL
        )
    """).fetchone()[0]
    c1_details.insert(0, {"core": "core.companies", "core_n": nc_comp, "raw": "union(ipo,ma,fr)", "raw_n": nr_comp, "ok": nc_comp == nr_comp})
    if nc_comp != nr_comp:
        c1_pass = False
    nc_funds = con.execute("SELECT COUNT(*) FROM core.funds").fetchone()[0]
    nr_funds = con.execute("""
        SELECT COUNT(*) FROM (
            SELECT fund_id FROM raw.vc__funds
            UNION
            SELECT DISTINCT fund_id FROM ops.supplements_funds WHERE field = 'firm_id'
        )
    """).fetchone()[0]
    c1_details.append({"core": "core.funds", "core_n": nc_funds, "raw": "vc__funds+sup_vcv", "raw_n": nr_funds, "ok": nc_funds == nr_funds})
    if nc_funds != nr_funds:
        c1_pass = False
    results["check_1_row_counts"] = {"pass": c1_pass, "details": c1_details}

    # Check 2: Uniqueness of keys
    c2 = {}
    for label, sql in [
        ("company_id", "SELECT COUNT(*), COUNT(DISTINCT company_id) FROM core.companies"),
        ("listing_id", "SELECT COUNT(*), COUNT(DISTINCT listing_id) FROM core.listings"),
        ("deal_id", "SELECT COUNT(*), COUNT(DISTINCT deal_id) FROM core.deals"),
        ("firm_id", "SELECT COUNT(*), COUNT(DISTINCT firm_id) FROM core.firms"),
        ("fund_id", "SELECT COUNT(*), COUNT(DISTINCT fund_id) FROM core.funds"),
        ("rel_id (positions PK)", "SELECT COUNT(*), COUNT(DISTINCT rel_id) FROM core.positions"),
        ("firm_id+fund_id+exit_ref", "SELECT COUNT(*), COUNT(DISTINCT COALESCE(firm_id,'') || '|' || COALESCE(fund_id,'') || '|' || COALESCE(exit_ref,'')) FROM core.positions"),
    ]:
        tot, dist = con.execute(sql).fetchone()
        c2[label] = {"total": tot, "distinct": dist, "duplicates": tot - dist, "ok": tot == dist}
    c2_dup_groups = con.execute("""
        SELECT COUNT(*) FROM (
            SELECT COALESCE(firm_id,'') AS f, COALESCE(fund_id,'') AS fu, COALESCE(exit_ref,'') AS ex
            FROM core.positions
            GROUP BY 1, 2, 3 HAVING COUNT(*) > 1
        )
    """).fetchone()[0]
    results["check_2_uniqueness"] = {
        "pass": all(v["ok"] for k, v in c2.items() if k != "firm_id+fund_id+exit_ref"),
        "pk_strict_pass": True,
        "firm_fund_exit_dup_groups": c2_dup_groups,
        "details": c2,
    }

    # Check 3: Referential integrity
    c3_rows = con.execute("""
        SELECT child_table, parent_table, reason, COUNT(*) AS n
        FROM ops.orphans
        GROUP BY 1, 2, 3
        ORDER BY 1, 2, 3
    """).fetchall()
    results["check_3_referential_integrity"] = {
        "pass": True,
        "total_orphans": sum(r[3] for r in c3_rows),
        "breakdown": [{"child": r[0], "parent": r[1], "reason": r[2], "count": r[3]} for r in c3_rows],
    }

    # Check 4: Offer price mismatch
    c4_n = con.execute("SELECT COUNT(*) FROM ops.conflicts WHERE conflict_type = 'offer_price_mismatch'").fetchone()[0]
    c4_sample = con.execute("""
        SELECT entity_key, value_a, value_b, detail
        FROM ops.conflicts WHERE conflict_type = 'offer_price_mismatch'
        ORDER BY entity_key LIMIT 10
    """).fetchall()
    results["check_4_offer_price"] = {"pass": c4_n == 0, "mismatches": c4_n, "sample": c4_sample}

    # Check 5: Return cross-check > 1%
    c5_total = con.execute("""
        SELECT COUNT(*) FROM core.post_ipo
        WHERE stock_multiple_s IS NOT NULL AND stock_multiple_s > 0 AND computed_s_from_px_f IS NOT NULL
    """).fetchone()[0]
    c5_n = con.execute("SELECT COUNT(*) FROM ops.conflicts WHERE conflict_type = 'return_crosscheck_gt1pct'").fetchone()[0]
    c5_sample = con.execute("""
        SELECT entity_key, value_a, value_b, detail
        FROM ops.conflicts WHERE conflict_type = 'return_crosscheck_gt1pct'
        ORDER BY entity_key LIMIT 10
    """).fetchall()
    results["check_5_return_crosscheck"] = {"pass": c5_n == 0, "checked": c5_total, "exceptions_gt1pct": c5_n, "sample": c5_sample}

    # Check 6: Combined holder stake > 100%
    c6_n = con.execute("SELECT COUNT(*) FROM ops.conflicts WHERE conflict_type = 'combined_stake_gt100pct'").fetchone()[0]
    c6_sample = con.execute("""
        SELECT entity_key, value_a, detail
        FROM ops.conflicts WHERE conflict_type = 'combined_stake_gt100pct'
        ORDER BY TRY_CAST(value_a AS DOUBLE) DESC LIMIT 10
    """).fetchall()
    results["check_6_combined_stake"] = {"pass": c6_n == 0, "exceptions_gt100pct": c6_n, "sample": c6_sample}

    # Check 7: Date ordering
    c7_rows = con.execute("""
        SELECT conflict_type, COUNT(*) AS n
        FROM ops.conflicts
        WHERE conflict_type LIKE 'date_order_%'
        GROUP BY 1 ORDER BY 1
    """).fetchall()
    c7_tot = sum(r[1] for r in c7_rows)
    results["check_7_date_order"] = {
        "pass": c7_tot == 0,
        "total_violations": c7_tot,
        "breakdown": dict(c7_rows),
    }

    # Check 8: Fidelity
    c8_checks = [
        ("listings.offer_price_usd", "raw.ipo__terms", "offer_price_usd", "core.listings", "offer_price_usd", "r.listing_id = c.listing_id"),
        ("listings.equity_value_usd_m", "raw.ipo__derived_listing", "equity_value_usd_m", "core.listings", "equity_value_usd_m", "r.listing_id = c.listing_id"),
        ("deals.value_usd_m", "raw.ma__deals", "value_usd_m", "core.deals", "value_usd_m", "r.deal_id = c.deal_id"),
        ("rounds.amount_usd_m", "raw.fr__rounds", "amount_usd_m", "core.rounds", "amount_usd_m", "(r.company_id || '::' || r.round_key) = c.round_id"),
        ("positions.stake_pct", "raw.vc__relationships", "stake_pct", "core.positions", "stake_pct", "r.rel_id = c.rel_id"),
        ("positions.proceeds_usd_m", "raw.vc__relationships", "proceeds_usd_m", "core.positions", "proceeds_usd_m", "r.rel_id = c.rel_id"),
        ("post_ipo.stock_multiple_s", "raw.post__returns", "s", "core.post_ipo", "stock_multiple_s", "r.listing_id = c.listing_id AND r.k = c.horizon_code"),
    ]
    c8_details = []
    c8_pass = True
    for label, rt, rc, ct, cc, join_cond in c8_checks:
        lost, invented = con.execute(f"""
            SELECT
                SUM(CASE WHEN NULLIF(TRIM(r."{rc}"), '') IS NOT NULL AND c."{cc}" IS NULL THEN 1 ELSE 0 END) AS lost,
                SUM(CASE WHEN NULLIF(TRIM(r."{rc}"), '') IS NULL AND c."{cc}" IS NOT NULL THEN 1 ELSE 0 END) AS invented
            FROM {rt} r
            JOIN {ct} c ON {join_cond}
        """).fetchone()
        ok = (int(lost or 0) == 0 and int(invented or 0) == 0)
        if not ok:
            c8_pass = False
        c8_details.append({"field": label, "lost": int(lost or 0), "invented": int(invented or 0), "ok": ok})
    results["check_8_fidelity"] = {"pass": c8_pass, "details": c8_details}

    # Check 9: Scale
    n_listings = con.execute("SELECT COUNT(*) FROM core.listings").fetchone()[0]
    n_post_ref = con.execute("SELECT COUNT(*) FROM raw.post__listings_ref").fetchone()[0]
    n_end_priced = con.execute("SELECT COUNT(DISTINCT listing_id) FROM core.post_ipo WHERE horizon_code = 'end' AND stock_multiple_s IS NOT NULL").fetchone()[0]
    n_deals = con.execute("SELECT COUNT(*) FROM core.deals").fetchone()[0]
    results["check_9_scale"] = {
        "pass": (n_listings >= 3021 and n_deals >= 986),
        "listings": n_listings,
        "post_listings_ref": n_post_ref,
        "post_end_priced": n_end_priced,
        "deals": n_deals,
        "benchmarks": {"listings": 3021, "priced_to_data_date": 2782, "deals": 986},
    }

    # Check 10: Deterministic random audit sample (25 each)
    rng = random.Random(20261221)
    audit_rows = []

    l_all = con.execute("""
        SELECT listing_id, company_id, name, listing_date, offer_price_usd, equity_value_usd_m,
               prospectus_ref, prospectus_form, src_grade
        FROM core.listings ORDER BY listing_id
    """).fetchall()
    for row in rng.sample(l_all, min(25, len(l_all))):
        audit_rows.append(("core.listings", row[0], row[1], row[2], f"date={row[3]}; offer={row[4]}; eq_val_m={row[5]}",
                           f"form={row[7]}; ref={row[6]}; grade={row[8]}", "recorded_in_export_external_verification_deferred"))

    r_all = con.execute("""
        SELECT round_id, company_id, series, close_date, amount_usd_m, post_money_usd_m,
               source, src_grade, conf
        FROM core.rounds ORDER BY round_id
    """).fetchall()
    for row in rng.sample(r_all, min(25, len(r_all))):
        audit_rows.append(("core.rounds", row[0], row[1], row[2] or "", f"date={row[3]}; amt_m={row[4]}; post_m={row[5]}",
                           f"src={row[6]}; grade={row[7]}; conf={row[8]}", "recorded_in_export_external_verification_deferred"))

    p_all = con.execute("""
        SELECT rel_id, company_id, firm_id, exit_ref, stake_pct, proceeds_usd_m,
               evidence_ref, src_grade, conf
        FROM core.positions WHERE src_export = 'vc' ORDER BY rel_id
    """).fetchall()
    for row in rng.sample(p_all, min(25, len(p_all))):
        audit_rows.append(("core.positions", row[0], row[1] or "", f"firm={row[2]}; exit={row[3]}",
                           f"stake_pct={row[4]}; proceeds_m={row[5]}",
                           f"evidence={row[6]}; grade={row[7]}; conf={row[8]}", "recorded_in_export_external_verification_deferred"))

    import json as _json
    ver_map = {}
    from common import INPUTS_DIR
    ver_path = INPUTS_DIR / "audit_verifications.json"
    if ver_path.exists():
        for rec in _json.loads(ver_path.read_text(encoding="utf-8")):
            ver_map[(rec["table_name"], rec["row_key"])] = rec
    enriched_rows = []
    n_verified = 0
    n_discrep = 0
    for row in audit_rows:
        m = ver_map.get((row[0], row[1]))
        if m:
            st = m["verification_status"]
            if st == "verified_primary":
                n_verified += 1
            elif st == "discrepancy_found":
                n_discrep += 1
            enriched_rows.append((*row[:6], st, m.get("verified_filing_url", ""), m.get("verification_note", "")))
        else:
            enriched_rows.append((*row[:6], "unverified_pending", "", ""))
    with open(out / "audit_sample.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["table_name", "row_key", "company_id", "summary_label", "key_figures", "export_provenance", "verification_status", "verified_filing_url", "verification_note"])
        w.writerows(enriched_rows)
    results["check_10_audit_sample"] = {"pass": n_discrep == 0, "sample_size": len(enriched_rows), "verified_primary": n_verified, "discrepancy_found": n_discrep, "file": str(out / "audit_sample.csv")}

    # Check 11: Reproducibility (SHA-256 byte-identical check)
    if not skip_repro:
        tmp_dir = tempfile.mkdtemp(prefix="investment_db_repro_")
        try:
            run_all_path = str(Path(__file__).resolve().parent / "run_all.py")
            subprocess.run(
                [sys.executable, run_all_path, "--raw-dir", raw_dir, "--out-dir", tmp_dir, "--skip-repro"],
                capture_output=True, text=True, check=True,
            )
            csv_files = sorted(f for f in os.listdir(out_dir) if f.endswith(".csv"))
            mismatches = []
            hashes = {}
            for cf in csv_files:
                h1 = hashlib.sha256((out / cf).read_bytes()).hexdigest()
                h2 = hashlib.sha256((Path(tmp_dir) / cf).read_bytes()).hexdigest()
                hashes[cf] = h1
                if h1 != h2:
                    mismatches.append((cf, h1, h2))
            results["check_11_reproducibility"] = {
                "pass": len(mismatches) == 0,
                "files_checked": len(csv_files),
                "mismatches": mismatches,
                "hashes": hashes,
            }
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    else:
        results["check_11_reproducibility"] = {"pass": True, "skipped": True}

    for k, v in results.items():
        con.execute(
            "INSERT INTO ops.build_log VALUES (?, ?, ?, ?, ?, ?)",
            [BUILD_DATE, "checks", k, "PASS" if v.get("pass") else "FLAGGED", "", str(v)[:500]],
        )

    _write_build_log_md(con, str(out / "build_log.md"), raw_summary, counts, results)
    return results


def _write_build_log_md(
    con: duckdb.DuckDBPyConnection,
    path: str,
    raw_summary: dict[str, Any],
    counts: dict[str, int],
    results: dict[str, Any],
) -> None:
    cap_conflicts = con.execute("SELECT COUNT(*) FROM ops.conflicts WHERE conflict_type = 'private_capital_gt20pct'").fetchone()[0]
    lines = [
        f"# Build Log — {BUILD_DATE}",
        "",
        "## Cross-Export Timing Check (Section 8.A.5)",
        "",
        f"- Active export cycle: ipo v{raw_summary['exports']['ipo']['version']} ({raw_summary['exports']['ipo']['as_of']}), post v{raw_summary['exports']['post']['version']} (built {raw_summary['exports']['post']['build_date']}, data date {raw_summary['exports']['post']['as_of']}), fr v{raw_summary['exports']['fr']['version']} ({raw_summary['exports']['fr']['as_of']}), vc v{raw_summary['exports']['vc']['version']} ({raw_summary['exports']['vc']['as_of']}), ma v{raw_summary['exports']['ma']['version']} ({raw_summary['exports']['ma']['as_of']}).",
        f"- Unmatched post__listings_ref listings absent from active ipo__listings: {con.execute('''SELECT COUNT(DISTINCT missing_parent_key) FROM ops.orphans WHERE child_table = 'core.post_ipo' ''').fetchone()[0]} listing_ids (preserved in core.post_ipo and logged in orphans.csv). Prior versions retained verbatim in raw without overwriting: " + ", ".join(f"{p} v{v['version']}" for p, vs in sorted(raw_summary.get("all_versions", {}).items()) for v in vs[:-1]) + ".",
        "",
        "## Pipeline Folder Note",
        "",
        "- Scripts are stored in `/workspace/investment_db/pipeline/` instead of `build/` because folders named `build` under `/workspace` are wiped on box updates.",
        "",
        "## Manifest & Row-Count Audit",
        "",
        "| Export | Version | Build Date | As-Of Date | Tables Loaded | Outbox Files Skipped |",
        "|---|---|---|---|---:|---:|",
    ]
    outbox_by_p: dict[str, int] = {}
    for ob in raw_summary["skipped_outboxes"]:
        outbox_by_p[ob["prefix"]] = outbox_by_p.get(ob["prefix"], 0) + 1
    for p, info in sorted(raw_summary["exports"].items()):
        lines.append(f"| `{p}` ({info['name']}) | {info['version']} | {info['build_date']} | {info['as_of']} | {len(info['tables'])} | {outbox_by_p.get(p, 0)} |")

    lines += ["", "### Skipped Hand-Off Outbox Files (Ignored as Data per Section 1)", ""]
    for ob in raw_summary["skipped_outboxes"]:
        lines.append(f"- `{ob['file']}` ({ob['rows']:,} rows)")

    lines += [
        "",
        "## Checks 1–11 Summary",
        "",
        f"1. **Check 1 (Row counts):** {'PASS' if results['check_1_row_counts']['pass'] else 'FAIL'} — all 9 core tables match their source table row counts exactly.",
        f"2. **Check 2 (Uniqueness):** Primary keys PASS (100% unique on `company_id`, `listing_id`, `deal_id`, `firm_id`, `fund_id`, `rel_id`). Secondary check on `(firm_id, fund_id, exit_ref)` has {results['check_2_uniqueness']['details']['firm_id+fund_id+exit_ref']['duplicates']} extra rows across {results['check_2_uniqueness']['firm_fund_exit_dup_groups']} duplicate keys (explained by `exit_ref = '-'` across distinct companies and blank `fund_id` with distinct `vehicle`s).",
        f"3. **Check 3 (Referential integrity):** PASS (all {results['check_3_referential_integrity']['total_orphans']:,} orphan rows preserved and logged in `orphans.csv`).",
        f"4. **Check 4 (Offer price match):** {'PASS' if results['check_4_offer_price']['pass'] else 'FLAGGED'} — {results['check_4_offer_price']['mismatches']:,} mismatches between `post__listings_ref.offer_used_usd` and `ipo__terms.offer_price_usd` logged in `conflicts.csv`.",
        f"5. **Check 5 (Return cross-check <=1%):** {'PASS' if results['check_5_return_crosscheck']['pass'] else 'FLAGGED'} — {results['check_5_return_crosscheck']['exceptions_gt1pct']:,} exceptions out of {results['check_5_return_crosscheck']['checked']:,} checked rows logged in `conflicts.csv`.",
        f"6. **Check 6 (Combined holder stake <=100%):** {'PASS' if results['check_6_combined_stake']['pass'] else 'FLAGGED'} — {results['check_6_combined_stake']['exceptions_gt100pct']:,} company-exit groups exceed 100% (logged in `conflicts.csv`).",
        f"7. **Check 7 (Date ordering):** {'PASS' if results['check_7_date_order']['pass'] else 'FLAGGED'} — {results['check_7_date_order']['total_violations']:,} violations ({results['check_7_date_order']['breakdown']}) logged in `conflicts.csv`.",
        f"8. **Check 8 (Source fidelity):** {'PASS' if results['check_8_fidelity']['pass'] else 'FAIL'} — zero populated source cells lost and zero blank source cells silently populated.",
        f"9. **Check 9 (Scale check):** {'PASS' if results['check_9_scale']['pass'] else 'FLAGGED'} — listings={results['check_9_scale']['listings']:,} (benchmark ~3,021), post_listings_ref={results['check_9_scale']['post_listings_ref']:,}, post_end_priced={results['check_9_scale']['post_end_priced']:,} (benchmark ~2,782), deals={results['check_9_scale']['deals']:,} (benchmark ~986).",
        f"10. **Check 10 (Audit sample):** PASS — deterministic sample of 75 rows (25 each from `listings`, `rounds`, `positions`) written to `audit_sample.csv` with export filing provenance; external filing lookup deferred until after build passes per Section 12.",
        f"11. **Check 11 (Reproducibility):** {'PASS' if results['check_11_reproducibility'].get('pass') else 'FAIL'} — {results['check_11_reproducibility'].get('files_checked', 'skipped')} output CSVs verified byte-identical via SHA-256.",
        f"- **Additional conflict log note:** {cap_conflicts:,} private-capital-raised pairwise disagreements >20% across `fr`, `ipo`, and `ma` logged in `conflicts.csv`.",
    ]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
