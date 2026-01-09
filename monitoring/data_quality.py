from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "market_dw.sqlite"


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Basic data quality checks on the Data Warehouse (SQLite).")
    p.add_argument("--db", type=str, default=str(DB_PATH), help="Path to SQLite DW.")
    return p.parse_args()


def _q(conn: sqlite3.Connection, sql: str) -> int:
    return conn.execute(sql).fetchone()[0]


def main() -> int:
    args = _parse_args()
    db_path = Path(args.db)

    if not db_path.exists():
        print(f"[ERROR] DB not found: {db_path}", file=sys.stderr)
        return 1

    conn = sqlite3.connect(db_path)
    try:
        # 1) Row counts
        n_assets = _q(conn, "SELECT COUNT(*) FROM dim_asset;")
        n_dates = _q(conn, "SELECT COUNT(*) FROM dim_date;")
        n_facts = _q(conn, "SELECT COUNT(*) FROM fact_market_daily;")

        print(f"[CHECK] dim_asset count: {n_assets}")
        print(f"[CHECK] dim_date count: {n_dates}")
        print(f"[CHECK] fact_market_daily count: {n_facts}")

        if n_assets < 1 or n_dates < 1 or n_facts < 1:
            print("[FAIL] Empty tables detected.", file=sys.stderr)
            return 1

        # 2) Null checks (critical fields)
        null_pk = _q(conn, "SELECT COUNT(*) FROM fact_market_daily WHERE date_id IS NULL OR asset_id IS NULL;")
        if null_pk > 0:
            print(f"[FAIL] NULL keys in fact_market_daily: {null_pk}", file=sys.stderr)
            return 1
        print("[PASS] No NULL keys in fact table.")

        # 3) Duplicate checks
        dup = _q(
            conn,
            """
            SELECT COUNT(*)
            FROM (
              SELECT date_id, asset_id, COUNT(*) c
              FROM fact_market_daily
              GROUP BY date_id, asset_id
              HAVING c > 1
            );
            """,
        )
        if dup > 0:
            print(f"[FAIL] Duplicates in fact_market_daily PK: {dup}", file=sys.stderr)
            return 1
        print("[PASS] No duplicates in fact table PK.")

        # 4) Sanity checks: prices should be > 0
        bad_prices = _q(conn, "SELECT COUNT(*) FROM fact_market_daily WHERE close <= 0 OR open <= 0;")
        if bad_prices > 0:
            print(f"[FAIL] Non-positive prices detected: {bad_prices}", file=sys.stderr)
            return 1
        print("[PASS] Prices are positive.")

        # 5) Volume should be >= 0
        bad_vol = _q(conn, "SELECT COUNT(*) FROM fact_market_daily WHERE volume < 0;")
        if bad_vol > 0:
            print(f"[FAIL] Negative volume detected: {bad_vol}", file=sys.stderr)
            return 1
        print("[PASS] Volume is non-negative.")

        print("[OK] DATA QUALITY CHECKS PASSED")
        return 0

    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
