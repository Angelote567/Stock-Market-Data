-- warehouse/create_schema.sql
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_market_daily;
DROP TABLE IF EXISTS dim_macro_daily;
DROP TABLE IF EXISTS dim_company;
DROP TABLE IF EXISTS dim_asset;
DROP TABLE IF EXISTS dim_date;

CREATE TABLE dim_date (
  date_id INTEGER PRIMARY KEY, 
  date TEXT NOT NULL UNIQUE, 
  year INTEGER,
  month INTEGER,
  day INTEGER,
  week INTEGER
);

CREATE TABLE dim_asset (
  asset_id INTEGER PRIMARY KEY AUTOINCREMENT,
  ticker TEXT NOT NULL UNIQUE
);

CREATE TABLE dim_company (
  ticker TEXT PRIMARY KEY,
  short_name TEXT,
  long_name TEXT,
  sector TEXT,
  industry TEXT,
  country TEXT,
  currency TEXT,
  exchange TEXT
);

-- Macro por fecha (puede tener nulos si ese día no hay dato)
CREATE TABLE dim_macro_daily (
  date_id INTEGER PRIMARY KEY,
  fed_funds_rate REAL,
  cpi REAL,
  unemployment_rate REAL,
  FOREIGN KEY(date_id) REFERENCES dim_date(date_id)
);

-- Tabla de hechos diaria
CREATE TABLE fact_market_daily (
  date_id INTEGER NOT NULL,
  asset_id INTEGER NOT NULL,
  open REAL,
  high REAL,
  low REAL,
  close REAL,
  adj_close REAL,
  volume REAL,
  daily_return REAL,
  ma_7 REAL,
  ma_30 REAL,
  vol_7 REAL,
  vol_30 REAL,
  is_earnings_day INTEGER DEFAULT 0,

  PRIMARY KEY(date_id, asset_id),
  FOREIGN KEY(date_id) REFERENCES dim_date(date_id),
  FOREIGN KEY(asset_id) REFERENCES dim_asset(asset_id)
);

CREATE INDEX idx_fact_date ON fact_market_daily(date_id);
CREATE INDEX idx_fact_asset ON fact_market_daily(asset_id);
