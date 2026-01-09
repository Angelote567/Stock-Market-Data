from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "market_dw.sqlite"
OUT_DIR = PROJECT_ROOT / "data" / "warehouse"
OUT_PATH = OUT_DIR / "dashboard_dataset.csv"


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Export a dashboard-ready dataset from the SQLite Data Warehouse.")
    p.add_argument("--db", type=str, default=str(DB_PATH), help="Path to SQLite DW.")
    p.add_argument("--out", type=str, default=str(OUT_PATH), help="Output CSV path.")
    return p.parse_args()


def main() -> int:
    args = _parse_args()
    db_path = Path(args.db)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)

    query = """
    SELECT
      d.date AS date,
      a.ticker AS ticker,
      c.sector AS sector,
      c.industry AS industry,

      f.open, f.high, f.low, f.close, f.volume,
      f.daily_return, f.ma_7, f.ma_30, f.vol_7, f.vol_30,
      f.is_earnings_day,

      m.fed_funds_rate,
      m.cpi,
      m.unemployment_rate
    FROM fact_market_daily f
    JOIN dim_date d ON d.date_id = f.date_id
    JOIN dim_asset a ON a.asset_id = f.asset_id
    LEFT JOIN dim_company c ON c.ticker = a.ticker
    LEFT JOIN dim_macro_daily m ON m.date_id = f.date_id
    ORDER BY d.date, a.ticker;
    """

    df = pd.read_sql_query(query, conn)
    conn.close()

    df.to_csv(out_path, index=False)
    print(f"[OK] Exported dashboard dataset -> {out_path} ({len(df)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
