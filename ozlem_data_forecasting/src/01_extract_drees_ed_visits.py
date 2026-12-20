"""Step 1 - Extract, transform and load (ETL) the daily emergency department (ED) visits.

Source
    DREES (statistics office of the French Ministry of Health), dataset A1:
    "Séries longues corrigées du nombre de passages aux urgences 2017 à 2023".
    One row per département and day. Values are corrected estimates calibrated by DREES
    against the annual hospital survey (SAE), which is why they contain decimals.

What this script does
    1. Extract   - downloads the rows of the eight Île-de-France départements from the
                   DREES open-data API (no account needed) and stores them unchanged in
                   data/raw/ (skipped if the raw file already exists; use --refresh to force).
    2. Transform - checks that every département has every day, sums the départements
                   per day and adds calendar variables used later by the models.
    3. Load      - writes the clean daily series to data/processed/idf_daily_ed_visits.csv.

Output columns
    date, visits, weekday (0 = Monday), month, holiday, day_after_holiday,
    day_before_holiday, covid_period
"""
from __future__ import annotations

import argparse
import io
import urllib.parse
import urllib.request

import pandas as pd

import config as cfg


def extract(refresh: bool = False) -> pd.DataFrame:
    """Download the raw Île-de-France rows from the DREES API (or read the local copy)."""
    if cfg.RAW_ED_FILE.exists() and not refresh:
        print(f"Using local raw file: {cfg.RAW_ED_FILE.name}")
        return pd.read_csv(cfg.RAW_ED_FILE, sep=";", dtype={"dep": str})

    departements = ", ".join(f'"{d}"' for d in cfg.IDF_DEPARTEMENTS)
    query = urllib.parse.urlencode({
        "where": f"dep in ({departements})",
        "delimiter": ";",
        "order_by": "date, dep",
    })
    url = f"{cfg.DREES_EXPORT_URL}?{query}"
    print("Downloading from the DREES open-data API ...")
    with urllib.request.urlopen(url, timeout=120) as response:
        text = response.read().decode("utf-8-sig")
    raw = pd.read_csv(io.StringIO(text), sep=";", dtype={"dep": str})
    raw.to_csv(cfg.RAW_ED_FILE, sep=";", index=False)
    print(f"Saved {len(raw):,} raw rows to {cfg.RAW_ED_FILE.name}")
    return raw


def transform(raw: pd.DataFrame) -> pd.DataFrame:
    """Validate the raw rows, aggregate them to the region and add calendar variables."""
    raw = raw.copy()
    raw["date"] = pd.to_datetime(raw["date"])

    # Validation: each département must have exactly one row for every day of 2017-2023.
    full_range = pd.date_range(cfg.START_DATE, cfg.END_DATE, freq="D")
    counts = raw.groupby("dep")["date"].nunique()
    missing = sorted(set(cfg.IDF_DEPARTEMENTS) - set(counts.index))
    if missing:
        raise ValueError(f"Départements missing from the download: {missing}")
    if (counts != len(full_range)).any() or raw.duplicated(["date", "dep"]).any():
        raise ValueError(f"Incomplete or duplicated département series:\n{counts}")
    if raw["nb_passages"].isna().any() or (raw["nb_passages"] < 0).any():
        raise ValueError("Missing or negative values found.")

    # Aggregation: Île-de-France = sum of the eight départements.
    daily = (raw.groupby("date")["nb_passages"].sum()
                .reindex(full_range).rename("visits").to_frame())
    daily.index.name = "date"

    # Calendar variables, all known in advance (usable as forecast inputs).
    holidays = cfg.french_public_holidays()
    daily["weekday"] = daily.index.day_of_week
    daily["month"] = daily.index.month
    daily["holiday"] = daily.index.isin(holidays).astype(int)
    daily["day_after_holiday"] = daily["holiday"].shift(1, fill_value=0).astype(int)
    daily["day_before_holiday"] = daily["holiday"].shift(-1, fill_value=0).astype(int)
    daily["covid_period"] = ((daily.index >= cfg.COVID_START)
                             & (daily.index <= cfg.COVID_END)).astype(int)
    return daily


def load(daily: pd.DataFrame) -> None:
    """Write the clean daily series."""
    daily.round({"visits": 1}).to_csv(cfg.DAILY_FILE)
    print(f"Saved {len(daily):,} days to {cfg.DAILY_FILE.relative_to(cfg.ROOT)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="download again from the API")
    args = parser.parse_args()

    daily_series = transform(extract(refresh=args.refresh))
    load(daily_series)
    print(f"Period: {daily_series.index.min():%d %b %Y} - {daily_series.index.max():%d %b %Y}; "
          f"mean {daily_series['visits'].mean():,.0f} visits per day")
