"""Step 01: Load ALL versions of the five raw exports verbatim into schema 'raw' without overwriting prior versions."""
from __future__ import annotations

import csv
import io
import os
import shutil
import tempfile
import zipfile
from typing import Any

import duckdb

from common import discover_all_zips


def load_raw(con: duckdb.DuckDBPyConnection, raw_dir: str) -> dict[str, Any]:
    con.execute("CREATE SCHEMA IF NOT EXISTS raw;")
    con.execute("CREATE SCHEMA IF NOT EXISTS core;")
    con.execute("CREATE SCHEMA IF NOT EXISTS views;")
    con.execute("CREATE SCHEMA IF NOT EXISTS ops;")

    con.execute("DROP TABLE IF EXISTS ops.raw_load_manifest;")
    con.execute("""
        CREATE TABLE ops.raw_load_manifest (
            prefix VARCHAR,
            zip_file VARCHAR,
            export_name VARCHAR,
            export_version VARCHAR,
            version_role VARCHAR,
            build_date VARCHAR,
            as_of VARCHAR,
            table_name VARCHAR,
            versioned_table_name VARCHAR,
            csv_file VARCHAR,
            status VARCHAR,
            manifest_rows INTEGER,
            actual_rows INTEGER,
            column_count INTEGER
        );
    """)

    all_zips = discover_all_zips(raw_dir)
    summary: dict[str, Any] = {
        "exports": {},
        "all_versions": {},
        "skipped_outboxes": [],
    }
    tmp_dir = tempfile.mkdtemp(prefix="raw_extract_")

    try:
        for prefix, versions in all_zips.items():
            summary["all_versions"][prefix] = []
            # Track versioned tables per logical table name so we can build _history views
            loaded_by_tbl: dict[str, list[str]] = {}

            for idx, entry in enumerate(versions):
                is_active = (idx == len(versions) - 1)
                role = "active" if is_active else "archived"
                zp = entry["zip_path"]
                exp_name = entry["name"]
                exp_ver = entry["version"]
                vslug = entry["version_slug"]
                build_date = entry["build_date"]
                as_of = entry["as_of"]
                m_tables = entry["manifest"].get("tables", {})

                ver_rec = {
                    "zip": entry["zip_file"],
                    "name": exp_name,
                    "version": exp_ver,
                    "version_slug": vslug,
                    "role": role,
                    "build_date": build_date,
                    "as_of": as_of,
                    "tables": {},
                }

                with zipfile.ZipFile(zp, "r") as zf:
                    csv_names = sorted(n for n in zf.namelist() if n.endswith(".csv"))
                    for cname in csv_names:
                        base = os.path.basename(cname)
                        short = base.split("__", 1)[1][:-4] if "__" in base else base[:-4]
                        tbl_name = base[:-4]
                        vtbl_name = f"{tbl_name}__v{vslug}"
                        m_entry = m_tables.get(short, m_tables.get(tbl_name, {}))
                        m_rows = m_entry.get("rows") if isinstance(m_entry, dict) else m_entry

                        text = zf.read(cname).decode("utf-8-sig")
                        reader = csv.reader(io.StringIO(text))
                        header = next(reader, [])
                        actual_rows = sum(1 for _ in reader)

                        if "_outbox_" in base or short.startswith("outbox_"):
                            con.execute(
                                "INSERT INTO ops.raw_load_manifest VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                [prefix, entry["zip_file"], exp_name, exp_ver, role, build_date, as_of,
                                 tbl_name, vtbl_name, base, "skipped_outbox", m_rows, actual_rows, len(header)],
                            )
                            if is_active:
                                summary["skipped_outboxes"].append({
                                    "prefix": prefix, "version": exp_ver, "file": base,
                                    "rows": actual_rows, "manifest_rows": m_rows,
                                })
                            continue

                        tmp_csv = os.path.join(tmp_dir, f"{vslug}__{base}")
                        with open(tmp_csv, "w", encoding="utf-8", newline="") as out_f:
                            out_f.write(text)

                        con.execute(f'DROP TABLE IF EXISTS raw."{vtbl_name}";')
                        if actual_rows == 0:
                            col_defs = ", ".join(f'"{c}" VARCHAR' for c in header)
                            con.execute(
                                f'CREATE TABLE raw."{vtbl_name}" ({col_defs}, _export_version VARCHAR, _as_of VARCHAR, _row_no INTEGER);'
                            )
                        else:
                            cols_dict = ", ".join(f"'{c}': 'VARCHAR'" for c in header)
                            sql_path = tmp_csv.replace("'", "''")
                            ev_sql = exp_ver.replace("'", "''")
                            ao_sql = as_of.replace("'", "''")
                            con.execute(f"""
                                CREATE TABLE raw."{vtbl_name}" AS
                                SELECT
                                    *,
                                    '{ev_sql}'::VARCHAR AS _export_version,
                                    '{ao_sql}'::VARCHAR AS _as_of,
                                    ROW_NUMBER() OVER ()::INTEGER AS _row_no
                                FROM read_csv(
                                    '{sql_path}',
                                    header=true,
                                    columns={{{cols_dict}}},
                                    nullstr='',
                                    strict_mode=false,
                                    quote='"',
                                    escape='"'
                                );
                            """)

                        loaded_by_tbl.setdefault(tbl_name, []).append(vtbl_name)
                        if is_active:
                            con.execute(f'DROP VIEW IF EXISTS raw."{tbl_name}";')
                            con.execute(f'DROP TABLE IF EXISTS raw."{tbl_name}";')
                            con.execute(f'CREATE VIEW raw."{tbl_name}" AS SELECT * FROM raw."{vtbl_name}";')

                        con.execute(
                            "INSERT INTO ops.raw_load_manifest VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            [prefix, entry["zip_file"], exp_name, exp_ver, role, build_date, as_of,
                             tbl_name, vtbl_name, base, "loaded", m_rows, actual_rows, len(header)],
                        )
                        ver_rec["tables"][tbl_name] = {
                            "versioned_table": vtbl_name,
                            "actual_rows": actual_rows,
                            "manifest_rows": m_rows,
                            "cols": len(header),
                        }

                summary["all_versions"][prefix].append(ver_rec)
                if is_active:
                    summary["exports"][prefix] = ver_rec

            # Create multi-version history views for any prefix with >1 version
            if len(versions) > 1:
                for tbl_name, vtbls in loaded_by_tbl.items():
                    union_sql = " UNION ALL BY NAME ".join(f'SELECT * FROM raw."{vt}"' for vt in vtbls)
                    con.execute(f'DROP VIEW IF EXISTS raw."{tbl_name}__history";')
                    con.execute(f'CREATE VIEW raw."{tbl_name}__history" AS {union_sql};')
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return summary
