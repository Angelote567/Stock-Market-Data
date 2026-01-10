from __future__ import annotations
import argparse
import datetime as dt
from pathlib import Path
import sys
import pandas as pd
import yfinance as yf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# Root for raw price data here
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "prices"

DEFAULT_TICKERS = ["ADBE", "NVO", "NA9.DE", "FISV"]

# Data ingestion arguments
def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest daily stock prices from Yahoo Finance (CSV raw layer).")
    parser.add_argument("--tickers", nargs="*", default=DEFAULT_TICKERS, help="List of tickers (Yahoo format).")
    parser.add_argument("--years", type=int, default=15, help="How many years of history to fetch.")
    parser.add_argument("--interval", type=str, default="1d", help="Data interval (default 1d).")
    parser.add_argument("--force-full", action="store_true", help="Ignore existing files and re-download all history.")
    return parser.parse_args()

# Take today's date in UTC to know the current date for data fetching
def _today_utc_date() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()

def _start_date(years: int) -> dt.date:
    return _today_utc_date() - dt.timedelta(days=int(years * 365.25))

# Create raw data directory if not exists
def _ensure_dirs() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

# Creates a safe name for the file
def _safe_filename(ticker: str) -> str:
    return "".join(c if c.isalnum() or c in "._-" else "_" for c in ticker)

# If we have existing data, read it...
def _read_existing_csv(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path)
    if df.empty:
        return None
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"]).dt.date
    return df

def _download_history(ticker: str, start: dt.date, end: dt.date, interval: str) -> pd.DataFrame:

    # Download data from yfinance
    t = yf.Ticker(ticker)
    df = t.history(
        start=start.isoformat(),
        end=end.isoformat(),
        interval=interval,
        auto_adjust=False,
        actions=False,
    )

    if df is None or df.empty:
        return pd.DataFrame()

    df = df.reset_index()

    # Normalize date column name (can be Date or Datetime)
    cols_lower = {c.lower(): c for c in df.columns}
    if "date" in cols_lower:
        df = df.rename(columns={cols_lower["date"]: "date"})
    elif "datetime" in cols_lower:
        df = df.rename(columns={cols_lower["datetime"]: "date"})
    else:
        raise ValueError(f"Could not find a date column for {ticker}. Columns: {df.columns.tolist()}")

    # Normalize OHLCV names
    rename = {}
    for c in df.columns:
        cl = str(c).strip().lower().replace(" ", "_")
        rename[c] = cl
    df = df.rename(columns=rename)

    # Ensure expected columns exist
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df["ticker"] = ticker

    # yfinance history() returns: open, high, low, close, volume, dividends, stock_splits
    # adj_close might not exist; we create it as NA (raw layer still consistent)
    if "adj_close" not in df.columns:
        df["adj_close"] = pd.NA

    # Keep only relevant columns
    keep = ["date", "ticker", "open", "high", "low", "close", "adj_close", "volume"]
    for col in keep:
        if col not in df.columns:
            df[col] = pd.NA

    df = df[keep].sort_values(["ticker", "date"]).drop_duplicates(["ticker", "date"])
    return df

    # Append new data to existing and save
def _append_and_save_csv(existing: pd.DataFrame | None, new_df: pd.DataFrame, out_path: Path) -> pd.DataFrame:
    if existing is None or existing.empty:
        merged = new_df
    else:
        merged = pd.concat([existing, new_df], ignore_index=True)
        merged = merged.sort_values(["ticker", "date"]).drop_duplicates(["ticker", "date"])

    merged.to_csv(out_path, index=False)
    return merged

    # Download and ingest data for one ticker
def ingest_one(ticker: str, years: int, interval: str, force_full: bool = False) -> None:
    _ensure_dirs()
    out_path = RAW_DIR / f"{_safe_filename(ticker)}.csv"

    existing = None if force_full else _read_existing_csv(out_path)

    start = _start_date(years)
    end = _today_utc_date() + dt.timedelta(days=1)  # end is exclusive

    if existing is not None and not existing.empty:
        last_date = pd.to_datetime(existing["date"]).max().date()
        start = max(start, last_date + dt.timedelta(days=1))

    if start >= end:
        print(f"[OK] {ticker}: up to date. No download needed.")
        return

    print(f"[INFO] Downloading {ticker} from {start} to {end} (interval={interval}) ...")
    new_df = _download_history(ticker, start=start, end=end, interval=interval)

    if new_df.empty:
        print(f"[WARN] No data returned for {ticker}. (Ticker may be wrong or unavailable)")
        return

    merged = _append_and_save_csv(existing, new_df, out_path)
    print(f"[OK] {ticker}: saved {len(merged)} rows -> {out_path}")

def main() -> int:
    args = _parse_args()

    failures = 0
    for t in args.tickers:
        try:
            ingest_one(t, years=args.years, interval=args.interval, force_full=args.force_full)
        except Exception as e:
            failures += 1
            print(f"[ERROR] {t}: {e}", file=sys.stderr)

    return 1 if failures else 0

if __name__ == "__main__":
    raise SystemExit(main())
