"""Shared helpers and constants for the five-export investment performance DB build."""
from __future__ import annotations

import csv
import glob
import json
import os
import re
import zipfile
from pathlib import Path
from typing import Any

import duckdb

BUILD_DATE = "2026-12-21"
REPO_ROOT = Path(__file__).resolve().parent.parent
INPUTS_DIR = REPO_ROOT / "inputs"
DEFAULT_RAW_DIR = str(INPUTS_DIR / "raw_exports")
DEFAULT_OUT_DIR = str(REPO_ROOT / "data")
DB_FILENAME = "investment_performance.duckdb"

ROUTE_LABELS = {"I": "IPO", "D": "Direct listing", "S": "SPAC merger", "M": "Other merger"}
BACKING_LABELS = {"V": "Venture", "G": "Growth equity", "C": "Corporate"}
DATE_BASIS_LABELS = {
    "t": "First trading day",
    "p": "Pricing day",
    "o": "Offer date (unspecified)",
    "c": "SPAC or merger closing",
}
OUTCOME_LABELS = {
    "A": "Acquired",
    "P": "Taken private",
    "M": "Merged for stock",
    "B": "Bankrupt",
    "L": "Liquidated",
    "D": "Delisted (still quoted)",
    "U": "Unknown",
}
HORIZON_LABELS = {
    "d1": "First-day close",
    "m6": "6 months",
    "y1": "1 year",
    "y2": "2 years",
    "y3": "3 years",
    "y5": "5 years",
    "end": "As-of date or exit",
    "l": "Latest close (listed <2y before as-of)",
}
PX_BASIS_LABELS = {
    "D": "Daily close",
    "M": "Interpolated month-end close",
    "H": "Implied by fund holdings",
    "T": "Transaction price",
    "X": "Exit value received",
    "E": "Other estimate",
}
DEAL_STATUS_LABELS = {"C": "Closed", "P": "Pending", "U": "Uncompleted/Terminated"}
VALUE_SCOPE_LABELS = {"c": "Whole company", "s": "Partial stake"}
ROUND_TYPE_LABELS = {
    "e": "Priced equity",
    "n": "Convertible note",
    "f": "SAFE",
    "s": "Secondary sale",
    "d": "Venture debt",
    "o": "Other",
}
STAKE_BASIS_LABELS = {
    "l": "At listing",
    "b": "Before offering",
    "a": "After offering / closing",
    "c": "Of target, as converted (M&A)",
    "f": "First 13F after listing",
}
VC_SET_LABELS = {
    "V": "vc-value holding",
    "G": "vc-value coverage register",
    "P": "Small-holder pilot",
    "F": "Small-holder full run",
    "M": "M&A full run / filed stakes",
    "S": "M&A fund-side / 2019-21 pilot",
    "I": "Investor-name lists",
    "A": "Agreement sweep",
    "D": "Chat",
    "C": "Press",
    "Q": "Prospectus holder-table sweep",
    "N": "M&A investor outbox",
    "L": "M&A holder-line outbox",
    "H": "IPO holder outbox",
}


def parse_version_tuple(ver: str) -> tuple[int, ...]:
    nums = re.findall(r"d+", ver or "")
    return tuple(int(x) for x in nums) if nums else (0,)


def version_slug(ver: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "_", (ver or "unknown").strip()).strip("_")


def load_manifest(zip_path: str) -> dict[str, Any]:
    with zipfile.ZipFile(zip_path, "r") as zf:
        m_names = [n for n in sorted(zf.namelist()) if n.endswith("manifest.json")]
        if not m_names:
            return {}
        return json.loads(zf.read(m_names[0]).decode("utf-8"))


def discover_all_zips(raw_dir: str) -> dict[str, list[dict[str, Any]]]:
    """Return {prefix: [versions sorted oldest -> newest]} across all zip archives in raw_dir."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for zp in sorted(glob.glob(os.path.join(raw_dir, "*.zip"))):
        with zipfile.ZipFile(zp, "r") as zf:
            prefix = None
            for n in sorted(zf.namelist()):
                base = os.path.basename(n)
                if base.endswith("__dict.csv") and "__" in base:
                    prefix = base.split("__", 1)[0]
                    break
            if not prefix:
                raise RuntimeError(f"Could not determine export prefix for {zp}")
        manifest = load_manifest(zp)
        ver = str(manifest.get("version", ""))
        entry = {
            "prefix": prefix,
            "zip_path": zp,
            "zip_file": os.path.basename(zp),
            "name": str(manifest.get("file", prefix)),
            "version": ver,
            "version_tuple": parse_version_tuple(ver),
            "version_slug": version_slug(ver),
            "build_date": str(manifest.get("date", "")),
            "as_of": str(manifest.get("as_of", "")),
            "manifest": manifest,
        }
        grouped.setdefault(prefix, []).append(entry)

    expected = {"ipo", "post", "ma", "fr", "vc"}
    missing = expected - set(grouped.keys())
    if missing:
        raise RuntimeError(f"Missing required export zips: {sorted(missing)}")

    for p in grouped:
        grouped[p].sort(key=lambda e: (e["version_tuple"], e["build_date"], e["zip_file"]))
    return dict(sorted(grouped.items()))


def export_query_to_csv(con: duckdb.DuckDBPyConnection, query: str, out_path: str) -> int:
    """Export a deterministic SQL query to UTF-8 CSV with LF line endings and empty string for NULL."""
    rel = con.execute(query)
    cols = [d[0] for d in rel.description]
    rows = rel.fetchall()
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(cols)
        for row in rows:
            out_row = []
            for v in row:
                if v is None:
                    out_row.append("")
                elif isinstance(v, bool):
                    out_row.append("true" if v else "false")
                else:
                    out_row.append(str(v))
            writer.writerow(out_row)
    return len(rows)


def sql_case_map(col_expr: str, mapping: dict[str, str]) -> str:
    parts = [f"WHEN {col_expr} = '{k}' THEN '{v.replace(chr(39), chr(39)*2)}'" for k, v in mapping.items()]
    return f"CASE {' '.join(parts)} ELSE NULL END"
