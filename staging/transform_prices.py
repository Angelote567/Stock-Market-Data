# staging/transform_prices.py
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_PRICES_DIR = PROJECT_ROOT / "data" / "raw" / "prices"
RAW_MACRO_PATH = PROJECT_ROOT / "data" / "raw" / "macro" / "fred_macro.csv"
RAW_PROFILE_PATH = PROJECT_ROOT / "data" / "raw" / "company" / "company_profile.csv"
RAW_EARNINGS_PATH = PROJECT_ROOT / "data" / "raw" / "company" / "earnings_dates.csv"

STAGING_DIR = PROJECT_ROOT / "data" / "staging"
OUT_PATH = STAGING_DIR / "market_daily_enriched.csv"

DEFAULT_TICKERS = ["ADBE", "NVO", "NA9.DE", "FISV"]

# Data transformation + integration arguments
def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Transform and integrate raw market datasets into staging (CSV).")
    p.add_argument("--tickers", nargs="*", default=DEFAULT_TICKERS, help="Tickers to include.")
    p.add_argument("--force", action="store_true", help="Overwrite staging output.")
    return p.parse_args()


def _ensure_dirs() -> None:
    STAGING_DIR.mkdir(parents=True, exist_ok=True)

# Read raw prices for a given ticker
def _read_prices(ticker: str) -> pd.DataFrame:
    path = RAW_PRICES_DIR / f"{ticker}.csv"
    if not path.exists():
        # fallback: if you used safe filenames in ingestion; keep it simple here:
        raise FileNotFoundError(f"Missing raw prices CSV: {path}")

    df = pd.read_csv(path)

    # normalize
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    df["ticker"] = df["ticker"].astype(str)

    # numeric cols
    for c in ["open", "high", "low", "close", "adj_close", "volume"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    df = df.dropna(subset=["date", "ticker", "close"])
    df = df.drop_duplicates(subset=["ticker", "date"]).sort_values(["ticker", "date"])
    return df

# Read and normalize macro data
def _read_macro() -> pd.DataFrame:
    # Normalize macro data
    df = pd.read_csv(RAW_MACRO_PATH)
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    # numeric all macro cols except date
    for c in df.columns:
        if c != "date":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["date"]).drop_duplicates(subset=["date"]).sort_values("date")
    return df

# Read and normalize company profile data
def _read_profile() -> pd.DataFrame:
    df = pd.read_csv(RAW_PROFILE_PATH)
    df["ticker"] = df["ticker"].astype(str)
    # Keep only useful columns
    keep = ["ticker", "short_name", "long_name", "sector", "industry", "country", "currency", "exchange"]
    for c in keep:
        if c not in df.columns:
            df[c] = pd.NA
    df = df[keep].drop_duplicates(subset=["ticker"])
    return df

# Read and normalize earnings dates data
def _read_earnings() -> pd.DataFrame:
    df = pd.read_csv(RAW_EARNINGS_PATH)
    if df.empty:
        return pd.DataFrame(columns=["ticker", "earnings_date", "is_earnings_day"])
    df["ticker"] = df["ticker"].astype(str)
    df["earnings_date"] = pd.to_datetime(df["earnings_date"], errors="coerce").dt.date
    df = df.dropna(subset=["ticker", "earnings_date"]).drop_duplicates(subset=["ticker", "earnings_date"])
    df["is_earnings_day"] = 1
    return df[["ticker", "earnings_date", "is_earnings_day"]]

# Add features to prices DataFrame
def _add_features(prices: pd.DataFrame) -> pd.DataFrame:
    # Daily return per ticker
    prices = prices.copy()
    prices["daily_return"] = prices.groupby("ticker")["close"].pct_change()

    # Moving averages
    prices["ma_7"] = prices.groupby("ticker")["close"].transform(lambda s: s.rolling(7).mean())
    prices["ma_30"] = prices.groupby("ticker")["close"].transform(lambda s: s.rolling(30).mean())

    # Rolling volatility (std of returns)
    prices["vol_7"] = prices.groupby("ticker")["daily_return"].transform(lambda s: s.rolling(7).std())
    prices["vol_30"] = prices.groupby("ticker")["daily_return"].transform(lambda s: s.rolling(30).std())

    return prices

def main() -> int:
    args = _parse_args()
    _ensure_dirs()

    if OUT_PATH.exists() and not args.force:
        print(f"[INFO] {OUT_PATH} already exists. Use --force to overwrite.")
        return 0

    # 1) Read + concat prices for selected tickers
    prices_list = []
    for t in args.tickers:
        prices_list.append(_read_prices(t))
    prices = pd.concat(prices_list, ignore_index=True)

    # 2) Features
    prices = _add_features(prices)

    # 3) Macro join by date (left join: keep all market dates)
    macro = _read_macro()
    merged = prices.merge(macro, on="date", how="left")

    # 4) Profile join by ticker
    profile = _read_profile()
    merged = merged.merge(profile, on="ticker", how="left")

    # 5) Earnings join: create flag
    earnings = _read_earnings()
    if not earnings.empty:
        merged = merged.merge(
            earnings,
            left_on=["ticker", "date"],
            right_on=["ticker", "earnings_date"],
            how="left",
        )
        merged = merged.drop(columns=["earnings_date"], errors="ignore")
        merged["is_earnings_day"] = merged["is_earnings_day"].fillna(0).astype(int)
    else:
        merged["is_earnings_day"] = 0

    # 6) Final cleanup
    merged = merged.sort_values(["ticker", "date"]).reset_index(drop=True)

    merged.to_csv(OUT_PATH, index=False)
    print(f"[OK] Saved staging dataset -> {OUT_PATH} ({len(merged)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
