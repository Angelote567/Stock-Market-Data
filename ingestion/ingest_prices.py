# ingestion/ingest_prices.py
from __future__ import annotations

import argparse
import datetime as dt
from datetime import timezone
from pathlib import Path
import sys

import pandas as pd
import yfinance as yf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "prices"

DEFAULT_TICKERS = ["ADBE", "NVO", "NA9.DE", "FISV"]  # si FISV falla, probaremos FI


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Ingest daily stock prices from Yahoo Finance (yfinance).")
    p.add_argument("--tickers", nargs="*", default=DEFAULT_TICKERS, help="Tickers (Yahoo format).")
    p.add_argument("--years", type=int, default=15, help="How many years of history to fetch.")
    p.add_argument("--interval", type=str, default="1d", help="Interval (default 1d).")
    p.add_argument("--force-full", action="store_true", help="Re-download all history ignoring existing files.")
    return p.parse_args()


def _today_utc_date() -> dt.date:
    return dt.datetime.now(timezone.utc).date()


def _start_date(years: int) -> dt.date:
    return _today_utc_date() - dt.timedelta(days=int(years * 365.25))


def _ensure_dirs() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)


def _read_existing(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    try:
        df = pd.read_parquet(path)
        df["date"] = pd.to_datetime(df["date"]).dt.date
        return df
    except Exception:
        return None


def _flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    yfinance puede devolver columnas MultiIndex. Aquí las aplanamos a strings.
    Ej: ('Close', 'ADBE') -> 'close'
    """
    if isinstance(df.columns, pd.MultiIndex):
        # Preferimos el primer nivel (Open/High/Low/Close/Adj Close/Volume)
        # y lo normalizamos. El segundo nivel suele ser el ticker.
        df.columns = [str(col[0]) for col in df.columns]
    return df


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    # Normaliza nombres a: open, high, low, close, adj_close, volume
    rename_map = {}
    for c in df.columns:
        # ya son strings después de flatten
        key = str(c).strip().lower().replace(" ", "_")
        rename_map[c] = key
    df = df.rename(columns=rename_map)

    # A veces viene "adj_close" o "adj_close" con otras variantes
    if "adj_close" not in df.columns and "adj_close" in df.columns:
        pass

    return df


def _download(ticker: str, start: dt.date, end: dt.date, interval: str) -> pd.DataFrame:
    df = yf.download(
        tickers=ticker,
        start=start.isoformat(),
        end=end.isoformat(),   # end es exclusivo
        interval=interval,
        auto_adjust=False,
        progress=False,
        group_by="column",
        threads=True,
    )

    if df is None or df.empty:
        return pd.DataFrame()

    # Index -> columna fecha
    df = df.reset_index()

    # Renombrar fecha a "date" si viene como "Date" o "Datetime"
    if "Date" in df.columns:
        df = df.rename(columns={"Date": "date"})
    elif "Datetime" in df.columns:
        df = df.rename(columns={"Datetime": "date"})

    # Aplanar si es MultiIndex (sobre todo para las columnas de precios)
    df = _flatten_columns(df)

    # Normalizar columnas
    df = _normalize_columns(df)

    if "date" not in df.columns:
        raise ValueError(f"Could not find 'date' column for {ticker}. Columns: {df.columns.tolist()}")

    df["date"] = pd.to_datetime(df["date"]).dt.date
    df["ticker"] = ticker

    keep = ["date", "ticker", "open", "high", "low", "close", "adj_close", "volume"]
    for col in keep:
        if col not in df.columns:
            df[col] = pd.NA

    df = df[keep].sort_values(["ticker", "date"]).drop_duplicates(["ticker", "date"])
    return df


def _append_and_save(existing: pd.DataFrame | None, new_df: pd.DataFrame, out_path: Path) -> pd.DataFrame:
    if existing is None or existing.empty:
        merged = new_df
    else:
        merged = pd.concat([existing, new_df], ignore_index=True)
        merged = merged.sort_values(["ticker", "date"]).drop_duplicates(["ticker", "date"])

    merged.to_parquet(out_path, index=False)
    return merged


def ingest_one(ticker: str, years: int, interval: str, force_full: bool = False) -> None:
    _ensure_dirs()
    out_path = RAW_DIR / f"{ticker}.parquet"

    existing = None if force_full else _read_existing(out_path)

    start = _start_date(years)
    end = _today_utc_date() + dt.timedelta(days=1)

    if existing is not None and not existing.empty:
        last_date = pd.to_datetime(existing["date"]).max().date()
        start = max(start, last_date + dt.timedelta(days=1))

    if start >= end:
        print(f"[OK] {ticker}: up to date. No download needed.")
        return

    print(f"[INFO] Downloading {ticker} from {start} to {end} (interval={interval}) ...")
    new_df = _download(ticker, start=start, end=end, interval=interval)

    if new_df.empty:
        print(f"[WARN] No data returned for {ticker}. (Ticker may be wrong or data unavailable)")
        return

    merged = _append_and_save(existing, new_df, out_path)
    print(f"[OK] {ticker}: saved {len(merged)} rows -> {out_path}")


def main() -> int:
    args = _parse_args()

    # Fallback para Fiserv
    tickers = args.tickers[:]
    if "FISV" in tickers:
        tickers = [t for t in tickers if t != "FISV"] + ["FISV", "FI"]

    # quitar duplicados manteniendo orden
    seen = set()
    tickers = [t for t in tickers if not (t in seen or seen.add(t))]

    failures = 0
    for t in tickers:
        try:
            ingest_one(t, years=args.years, interval=args.interval, force_full=args.force_full)
        except Exception as e:
            failures += 1
            print(f"[ERROR] {t}: {e}", file=sys.stderr)

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
