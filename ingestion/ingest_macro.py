# ingestion/ingest_macro.py
from __future__ import annotations

import argparse
import datetime as dt
import os
from pathlib import Path
import sys

import pandas as pd
from fredapi import Fred

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# Root for raw macro data here
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "macro"

# Default FRED series to download
DEFAULT_SERIES = {
    "FEDFUNDS": "fed_funds_rate",   # Federal Funds Rate
    "CPIAUCSL": "cpi",              # Consumer Price Index (All Urban Consumers)
    "UNRATE": "unemployment_rate",  # Unemployment Rate
}

# Data ingestion arguments
def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest macro indicators from FRED (CSV raw layer).")
    parser.add_argument("--years", type=int, default=15, help="How many years of history to fetch.")
    parser.add_argument("--force-full", action="store_true", help="Ignore existing file and re-download all history.")
    return parser.parse_args()

def _today_utc_date() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()

def _start_date(years: int) -> dt.date:
    return _today_utc_date() - dt.timedelta(days=int(years * 365.25))

def _ensure_dirs() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

def _read_existing_csv(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path)
    if df.empty:
        return None
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df

# Download a single FRED series
def _fetch_series(fred: Fred, series_id: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    s = fred.get_series(series_id, observation_start=start.isoformat(), observation_end=end.isoformat())
    df = s.to_frame(name=series_id).reset_index()
    df = df.rename(columns={"index": "date"})
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df

def main() -> int:
    args = _parse_args()
    _ensure_dirs()

    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        print("[ERROR] Missing FRED_API_KEY env var. Example: export FRED_API_KEY='YOUR_KEY'", file=sys.stderr)
        return 1

    out_path = RAW_DIR / "fred_macro.csv"

    existing = None if args.force_full else _read_existing_csv(out_path)

    start = _start_date(args.years)
    end = _today_utc_date()

    if existing is not None and not existing.empty:
        last_date = pd.to_datetime(existing["date"]).max().date()
        start = max(start, last_date + dt.timedelta(days=1))

    # Si no hay nada nuevo, aún así dejamos el fichero
    if start > end:
        print("[OK] Macro: up to date. No download needed.")
        return 0

    print(f"[INFO] Downloading FRED series from {start} to {end} ...")

    fred = Fred(api_key=api_key)

    dfs = []
    for series_id, friendly_name in DEFAULT_SERIES.items():
        try:
            df = _fetch_series(fred, series_id, start=start, end=end)
            df = df.rename(columns={series_id: friendly_name})
            dfs.append(df)
            print(f"[OK] {series_id} -> {friendly_name}: {len(df)} rows")
        except Exception as e:
            print(f"[ERROR] Failed {series_id}: {e}", file=sys.stderr)

    if not dfs:
        print("[ERROR] No macro series could be downloaded.", file=sys.stderr)
        return 1

    # Merge por fecha (outer para no perder meses/trimestres)
    merged = dfs[0]
    for df in dfs[1:]:
        merged = merged.merge(df, on="date", how="outer")

    merged = merged.sort_values("date")

    # Append con existing
    if existing is not None and not existing.empty and not args.force_full:
        final = pd.concat([existing, merged], ignore_index=True)
        final = final.sort_values("date").drop_duplicates("date")
    else:
        final = merged.drop_duplicates("date")

    final.to_csv(out_path, index=False)
    print(f"[OK] Saved macro dataset -> {out_path} ({len(final)} rows)")

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
