# ingestion/ingest_company_info.py
from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path
import sys

import pandas as pd
import yfinance as yf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = PROJECT_ROOT / "data" / "raw" / "company"

DEFAULT_TICKERS = ["ADBE", "NVO", "NA9.DE", "FISV"]  # si FISV fallase, usa "FI"


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Ingest company profile + earnings dates from Yahoo Finance (yfinance).")
    p.add_argument("--tickers", nargs="*", default=DEFAULT_TICKERS, help="List of tickers.")
    p.add_argument("--years", type=int, default=15, help="How many years back to keep earnings dates (if available).")
    p.add_argument("--force", action="store_true", help="Overwrite output CSVs.")
    return p.parse_args()


def _ensure_dirs() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)


def _today_utc_date() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()


def _start_date(years: int) -> dt.date:
    return _today_utc_date() - dt.timedelta(days=int(years * 365.25))


def _safe_get(d: dict, key: str):
    val = d.get(key)
    # yfinance a veces devuelve objetos raros; normalizamos a str/None si hace falta
    if isinstance(val, (list, dict, tuple, set)):
        return str(val)
    return val


def _fetch_profile(ticker: str) -> dict:
    t = yf.Ticker(ticker)

    # yfinance tiene .info pero puede ser lento; lo intentamos y si falla, devolvemos mínimos
    info = {}
    try:
        info = t.get_info()
        if not isinstance(info, dict):
            info = {}
    except Exception:
        info = {}

    row = {
        "ticker": ticker,
        "short_name": _safe_get(info, "shortName"),
        "long_name": _safe_get(info, "longName"),
        "sector": _safe_get(info, "sector"),
        "industry": _safe_get(info, "industry"),
        "country": _safe_get(info, "country"),
        "currency": _safe_get(info, "currency"),
        "exchange": _safe_get(info, "exchange"),
        "website": _safe_get(info, "website"),
    }
    return row


def _fetch_earnings_dates(ticker: str) -> pd.DataFrame:
    """
    Attempt to retrieve earnings dates. Availability depends on the asset.
    yfinance sometimes returns a DataFrame with index as dates.
    """
    t = yf.Ticker(ticker)

    # Newer yfinance versions have get_earnings_dates
    try:
        ed = t.get_earnings_dates(limit=1000)
        if isinstance(ed, pd.DataFrame) and not ed.empty:
            df = ed.reset_index()
            # The date column name varies; normalize
            if "Earnings Date" in df.columns:
                df = df.rename(columns={"Earnings Date": "earnings_date"})
            elif "index" in df.columns:
                df = df.rename(columns={"index": "earnings_date"})
            else:
                # find a datetime-like column
                dt_cols = [c for c in df.columns if "date" in str(c).lower()]
                if dt_cols:
                    df = df.rename(columns={dt_cols[0]: "earnings_date"})
                else:
                    df["earnings_date"] = pd.NaT

            df["earnings_date"] = pd.to_datetime(df["earnings_date"], errors="coerce").dt.date
            df["ticker"] = ticker

            # keep only a few useful columns if present
            keep = ["ticker", "earnings_date"]
            for c in ["EPS Estimate", "Reported EPS", "Surprise(%)"]:
                if c in df.columns:
                    keep.append(c)
            df = df[keep].dropna(subset=["earnings_date"]).drop_duplicates(["ticker", "earnings_date"])
            return df
    except Exception:
        pass

    # Fallback: no earnings available
    return pd.DataFrame(columns=["ticker", "earnings_date"])


def main() -> int:
    args = _parse_args()
    _ensure_dirs()

    start_keep = _start_date(args.years)

    profiles = []
    earnings_all = []

    for ticker in args.tickers:
        try:
            print(f"[INFO] Fetching profile for {ticker} ...")
            profiles.append(_fetch_profile(ticker))
            print(f"[OK] Profile: {ticker}")
        except Exception as e:
            print(f"[ERROR] Profile {ticker}: {e}", file=sys.stderr)

        try:
            print(f"[INFO] Fetching earnings dates for {ticker} ...")
            edf = _fetch_earnings_dates(ticker)
            if not edf.empty:
                edf = edf[edf["earnings_date"] >= start_keep]
                earnings_all.append(edf)
                print(f"[OK] Earnings: {ticker} ({len(edf)} rows)")
            else:
                print(f"[WARN] Earnings: {ticker} (no data)")
        except Exception as e:
            print(f"[ERROR] Earnings {ticker}: {e}", file=sys.stderr)

    profile_df = pd.DataFrame(profiles)

    earnings_df = pd.concat(earnings_all, ignore_index=True) if earnings_all else pd.DataFrame(
        columns=["ticker", "earnings_date"]
    )

    profile_path = OUT_DIR / "company_profile.csv"
    earnings_path = OUT_DIR / "earnings_dates.csv"

    if (profile_path.exists() or earnings_path.exists()) and not args.force:
        print("[INFO] Output files already exist. Use --force to overwrite.")
        print(f" - {profile_path}")
        print(f" - {earnings_path}")
        return 0

    profile_df.to_csv(profile_path, index=False)
    earnings_df.to_csv(earnings_path, index=False)

    print(f"[OK] Saved -> {profile_path} ({len(profile_df)} rows)")
    print(f"[OK] Saved -> {earnings_path} ({len(earnings_df)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
