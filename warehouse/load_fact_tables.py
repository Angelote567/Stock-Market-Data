from __future__ import annotations
from pathlib import Path
import argparse
import sqlite3
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]

STAGING_PATH = PROJECT_ROOT / "data" / "staging" / "market_daily_enriched.csv" # input staging file
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "market_dw.sqlite" # output DW file
SCHEMA_PATH = PROJECT_ROOT / "warehouse" / "create_schema.sql" # SQL schema file

def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Load staging dataset into SQLite Data Warehouse (star schema).")
    p.add_argument("--recreate", action="store_true", help="Recreate schema (drops tables) before loading.")
    return p.parse_args()

# Ensure necessary directories exist
def _ensure_dirs() -> None:
    (PROJECT_ROOT / "data" / "warehouse").mkdir(parents=True, exist_ok=True)

# Convert date to integer YYYYMMDD format
def _date_id(d: pd.Series) -> pd.Series:
    # date -> YYYYMMDD integer
    dt_ = pd.to_datetime(d, errors="coerce")
    return (dt_.dt.year * 10000 + dt_.dt.month * 100 + dt_.dt.day).astype("Int64")

# Execute schema SQL script
def _exec_schema(conn: sqlite3.Connection) -> None:
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn.executescript(sql)
    conn.commit()

def main() -> int:
    args = _parse_args()
    _ensure_dirs()

    if not STAGING_PATH.exists():
        raise FileNotFoundError(f"Missing staging file: {STAGING_PATH}. Run staging/transform_prices.py first.")

    df = pd.read_csv(STAGING_PATH)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date", "ticker"]).copy()
    df["date_id"] = _date_id(df["date"])
    df["date_str"] = df["date"].dt.date.astype(str)

    conn = sqlite3.connect(DB_PATH)

    try:
        if args.recreate or not DB_PATH.exists():
            _exec_schema(conn)

        # Date dimension
        dim_date = pd.DataFrame({
            "date_id": df["date_id"],
            "date": df["date_str"],
            "year": df["date"].dt.year,
            "month": df["date"].dt.month,
            "day": df["date"].dt.day,
            "week": df["date"].dt.isocalendar().week.astype(int),
        }).drop_duplicates(subset=["date_id"])

        dim_date.to_sql("dim_date", conn, if_exists="append", index=False)
        conn.commit()

        # Dim asset
        dim_asset = pd.DataFrame({"ticker": sorted(df["ticker"].astype(str).unique().tolist())})
        dim_asset.to_sql("dim_asset", conn, if_exists="append", index=False)
        conn.commit()

        # Map ticker -> asset_id
        asset_map = pd.read_sql_query("SELECT asset_id, ticker FROM dim_asset", conn)
        df = df.merge(asset_map, on="ticker", how="left")

        # Dim company
        company_cols = ["ticker", "short_name", "long_name", "sector", "industry", "country", "currency", "exchange"]
        for c in company_cols:
            if c not in df.columns:
                df[c] = pd.NA

        dim_company = df[company_cols].drop_duplicates(subset=["ticker"])
        # Replace into: easiest in sqlite is to upsert manually; for simplicity: delete then insert
        conn.execute("DELETE FROM dim_company;")
        conn.commit()
        dim_company.to_sql("dim_company", conn, if_exists="append", index=False)
        conn.commit()

        # Dim macro daily
        macro_cols = ["fed_funds_rate", "cpi", "unemployment_rate"]
        for c in macro_cols:
            if c not in df.columns:
                df[c] = pd.NA

        dim_macro = df[["date_id"] + macro_cols].drop_duplicates(subset=["date_id"])
        conn.execute("DELETE FROM dim_macro_daily;")
        conn.commit()
        dim_macro.to_sql("dim_macro_daily", conn, if_exists="append", index=False)
        conn.commit()

        # Fact market daily
        fact_cols = [
            "date_id", "asset_id",
            "open", "high", "low", "close", "adj_close", "volume",
            "daily_return", "ma_7", "ma_30", "vol_7", "vol_30",
            "is_earnings_day"
        ]
        for c in fact_cols:
            if c not in df.columns:
                df[c] = pd.NA

        fact = df[fact_cols].drop_duplicates(subset=["date_id", "asset_id"]).copy()

        # Recreate fact (simple approach for course project)
        conn.execute("DELETE FROM fact_market_daily;")
        conn.commit()

        fact.to_sql("fact_market_daily", conn, if_exists="append", index=False)
        conn.commit()

        # Sanity check: counts
        n_dates = conn.execute("SELECT COUNT(*) FROM dim_date").fetchone()[0]
        n_assets = conn.execute("SELECT COUNT(*) FROM dim_asset").fetchone()[0]
        n_facts = conn.execute("SELECT COUNT(*) FROM fact_market_daily").fetchone()[0]
        print(f"[OK] Loaded DW -> {DB_PATH}")
        print(f" - dim_date: {n_dates}")
        print(f" - dim_asset: {n_assets}")
        print(f" - fact_market_daily: {n_facts}")

    finally:
        conn.close()

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
