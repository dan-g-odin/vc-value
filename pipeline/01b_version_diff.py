"""Step 01b: Section 8.A version diff between previous and active versions of any upgraded export."""
from __future__ import annotations

from typing import Any

import duckdb

# Key column & material fields per table for Section 8.A.3 auditing
TABLE_DIFF_SPECS: dict[str, dict[str, Any]] = {
    "ipo__listings": {
        "pk": "listing_id",
        "material_cols": ["company_id", "listing_date", "route", "backing", "founded_year"],
    },
    "ipo__terms": {
        "pk": "listing_id",
        "material_cols": ["offer_price_usd", "shares_offered_m", "shares_out_m", "secondary_shares_m", "exchange"],
    },
    "ipo__derived_listing": {
        "pk": "listing_id",
        "material_cols": ["equity_value_usd_m", "gross_proceeds_usd_m"],
    },
    "ipo__profile": {
        "pk": "listing_id",
        "material_cols": ["capital_raised_usd_m", "sector_group", "hq_country"],
    },
    "ipo__spac_terms": {
        "pk": "listing_id",
        "material_cols": ["spac_name", "close_date", "pipe_usd_m"],
    },
}


def compute_version_diffs(con: duckdb.DuckDBPyConnection, raw_summary: dict[str, Any]) -> dict[str, Any]:
    con.execute("DROP TABLE IF EXISTS ops.version_diffs;")
    con.execute("""
        CREATE TABLE ops.version_diffs (
            prefix VARCHAR,
            old_version VARCHAR,
            new_version VARCHAR,
            table_name VARCHAR,
            old_rows INTEGER,
            new_rows INTEGER,
            rows_added INTEGER,
            rows_removed INTEGER,
            rows_changed INTEGER,
            material_overwrites INTEGER,
            unexplained_changes INTEGER,
            added_columns VARCHAR,
            removed_columns VARCHAR
        );
    """)

    con.execute("DROP TABLE IF EXISTS ops.version_material_changes;")
    con.execute("""
        CREATE TABLE ops.version_material_changes (
            prefix VARCHAR,
            old_version VARCHAR,
            new_version VARCHAR,
            table_name VARCHAR,
            change_kind VARCHAR,
            row_key VARCHAR,
            field_name VARCHAR,
            old_value VARCHAR,
            new_value VARCHAR,
            stated_reason VARCHAR,
            explained BOOLEAN
        );
    """)

    report: dict[str, Any] = {"upgrades": []}

    for prefix, versions in sorted(raw_summary["all_versions"].items()):
        if len(versions) < 2:
            continue
        prev_v = versions[-2]
        curr_v = versions[-1]
        old_ver = prev_v["version"]
        new_ver = curr_v["version"]

        # Load stated reasons from new version's prov, id_changes, and listings.note if present
        prov_map: dict[tuple[str, str], str] = {}
        if f"{prefix}__prov" in curr_v["tables"]:
            vt = curr_v["tables"][f"{prefix}__prov"]["versioned_table"]
            for r_id, fld, kind, note in con.execute(f'SELECT row_id, field, kind, note FROM raw."{vt}"').fetchall():
                prov_map[(r_id or "", fld or "")] = f"{prefix}__prov({kind}): {(note or '')[:120]}"

        idc_map: dict[str, str] = {}
        if f"{prefix}__id_changes" in curr_v["tables"]:
            vt = curr_v["tables"][f"{prefix}__id_changes"]["versioned_table"]
            for old_id, new_id, reason in con.execute(f'SELECT old_id, new_id, reason FROM raw."{vt}"').fetchall():
                idc_map[old_id or ""] = f"{prefix}__id_changes(->{new_id}): {(reason or '')[:120]}"

        note_map: dict[str, str] = {}
        if f"{prefix}__listings" in curr_v["tables"]:
            vt = curr_v["tables"][f"{prefix}__listings"]["versioned_table"]
            for lid, note in con.execute(f'SELECT listing_id, note FROM raw."{vt}" WHERE note IS NOT NULL').fetchall():
                note_map[lid] = f"listing.note: {(note or '')[:100]}"

        upgrade_rec = {
            "prefix": prefix,
            "old_version": old_ver,
            "old_as_of": prev_v["as_of"],
            "new_version": new_ver,
            "new_as_of": curr_v["as_of"],
            "tables": [],
            "material_changes": [],
            "unexplained_count": 0,
        }

        all_tbls = sorted(set(prev_v["tables"]) | set(curr_v["tables"]))
        for tbl in all_tbls:
            old_info = prev_v["tables"].get(tbl)
            new_info = curr_v["tables"].get(tbl)
            old_rows = old_info["actual_rows"] if old_info else 0
            new_rows = new_info["actual_rows"] if new_info else 0

            old_cols = [r[0] for r in con.execute(f'DESCRIBE raw."{old_info["versioned_table"]}"').fetchall() if not r[0].startswith("_")] if old_info else []
            new_cols = [r[0] for r in con.execute(f'DESCRIBE raw."{new_info["versioned_table"]}"').fetchall() if not r[0].startswith("_")] if new_info else []
            added_cols = [c for c in new_cols if c not in old_cols]
            removed_cols = [c for c in old_cols if c not in new_cols]

            rows_added = max(0, new_rows - old_rows)
            rows_removed = max(0, old_rows - new_rows)
            rows_changed = 0
            mat_overwrites = 0
            unexplained = 0

            spec = TABLE_DIFF_SPECS.get(tbl)
            if spec and old_info and new_info:
                pk = spec["pk"]
                ovt = old_info["versioned_table"]
                nvt = new_info["versioned_table"]
                common_cols = [c for c in old_cols if c in new_cols]

                old_map = {
                    row[0]: dict(zip(common_cols, row[1:]))
                    for row in con.execute(f'SELECT "{pk}", ' + ", ".join(f'"{c}"' for c in common_cols) + f' FROM raw."{ovt}"').fetchall()
                }
                new_map = {
                    row[0]: dict(zip(common_cols, row[1:]))
                    for row in con.execute(f'SELECT "{pk}", ' + ", ".join(f'"{c}"' for c in common_cols) + f' FROM raw."{nvt}"').fetchall()
                }
                added_keys = sorted(set(new_map) - set(old_map))
                removed_keys = sorted(set(old_map) - set(new_map))
                rows_added = len(added_keys)
                rows_removed = len(removed_keys)

                for rk in removed_keys:
                    reason = idc_map.get(rk, "")
                    explained = bool(reason)
                    if not explained:
                        unexplained += 1
                    con.execute(
                        "INSERT INTO ops.version_material_changes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        [prefix, old_ver, new_ver, tbl, "row_removed", rk, pk, rk, "", reason, explained],
                    )
                    upgrade_rec["material_changes"].append({
                        "table": tbl, "kind": "row_removed", "key": rk, "field": pk,
                        "old": rk, "new": "", "reason": reason, "explained": explained,
                    })

                for k in sorted(set(old_map) & set(new_map)):
                    orow, nrow = old_map[k], new_map[k]
                    if any((orow[c] or "") != (nrow[c] or "") for c in common_cols):
                        rows_changed += 1
                    for mc in spec["material_cols"]:
                        ov = orow.get(mc) or ""
                        nv = nrow.get(mc) or ""
                        if ov != "" and nv != ov:
                            mat_overwrites += 1
                            reason = prov_map.get((k, mc)) or idc_map.get(ov) or note_map.get(k, "")
                            explained = bool(reason)
                            if not explained:
                                unexplained += 1
                            con.execute(
                                "INSERT INTO ops.version_material_changes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                [prefix, old_ver, new_ver, tbl, "value_overwrite", k, mc, ov, nv, reason, explained],
                            )
                            upgrade_rec["material_changes"].append({
                                "table": tbl, "kind": "value_overwrite", "key": k, "field": mc,
                                "old": ov, "new": nv, "reason": reason, "explained": explained,
                            })

            upgrade_rec["unexplained_count"] += unexplained
            con.execute(
                "INSERT INTO ops.version_diffs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [prefix, old_ver, new_ver, tbl, old_rows, new_rows, rows_added, rows_removed,
                 rows_changed, mat_overwrites, unexplained, ",".join(added_cols), ",".join(removed_cols)],
            )
            upgrade_rec["tables"].append({
                "table": tbl, "old_rows": old_rows, "new_rows": new_rows,
                "added": rows_added, "removed": rows_removed, "changed": rows_changed,
                "material_overwrites": mat_overwrites, "unexplained": unexplained,
                "added_cols": added_cols, "removed_cols": removed_cols,
            })

        report["upgrades"].append(upgrade_rec)

    return report
