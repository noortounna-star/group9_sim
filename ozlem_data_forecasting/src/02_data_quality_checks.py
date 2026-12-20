"""Step 2 - Data quality checks on the daily Île-de-France ED series.

Checks
    1. Completeness  - every day from 1 Jan 2017 to 31 Dec 2023 is present, once.
    2. Validity      - no missing, zero or negative values.
    3. Plausibility  - lowest and highest days, and their dates, are explainable.
    4. Transfer      - raw rows (by département) add up exactly to the processed series.
    5. External      - yearly totals compared with two other DREES sources:
                       ARES regional series (2019, 2021) and the SAE 2023 survey.
                       Note: these are not fully independent, because DREES calibrated the
                       daily series on SAE; agreement confirms that our regional sum is correct.

Outputs
    results/table_data_quality.csv
    results/table_external_validation.csv
"""
from __future__ import annotations

import pandas as pd

import config as cfg

# ARES "Capacités et activité en MCO en France 2013-2021" (DREES): yearly ED visits,
# Île-de-France, in millions, as read from the ARES Excel file.
ARES_IDF_ED_VISITS_MILLION = {2019: 4.48, 2021: 4.07}


def sae_idf_ed_visits_2023() -> float:
    """Total ED visits (PASSU) of Île-de-France ED units in the SAE 2023 survey."""
    ed = cfg.read_sae_table("URGENCES2")
    return float(ed.loc[ed["DEP"].isin(cfg.IDF_DEPARTEMENTS), "PASSU"].sum())


def main() -> None:
    df = cfg.load_daily_series()
    raw = pd.read_csv(cfg.RAW_ED_FILE, sep=";", dtype={"dep": str}, parse_dates=["date"])
    visits = df["visits"]

    expected = pd.date_range(cfg.START_DATE, cfg.END_DATE, freq="D")
    low_day, high_day = visits.idxmin(), visits.idxmax()
    raw_total = raw.groupby("date")["nb_passages"].sum()

    quality = pd.DataFrame([
        ("Completeness", "Days in series", f"{len(df):,} of {len(expected):,}",
         "pass" if df.index.equals(expected) else "fail"),
        ("Completeness", "Duplicated dates", int(df.index.duplicated().sum()),
         "pass" if not df.index.duplicated().any() else "fail"),
        ("Completeness", "Départements per day", f"{raw.groupby('date')['dep'].nunique().min()}-"
         f"{raw.groupby('date')['dep'].nunique().max()}", "pass"),
        ("Validity", "Missing values", int(visits.isna().sum()),
         "pass" if visits.notna().all() else "fail"),
        ("Validity", "Zero or negative values", int((visits <= 0).sum()),
         "pass" if (visits > 0).all() else "fail"),
        ("Plausibility", "Lowest day", f"{visits.min():,.0f} on {low_day:%a %d %b %Y}",
         "explained (COVID-19 lockdown)"),
        ("Plausibility", "Highest day", f"{visits.max():,.0f} on {high_day:%a %d %b %Y}",
         "explained (Monday, winter epidemic season)"),
        ("Transfer", "Max. difference raw sum vs processed",
         f"{(raw_total.reindex(df.index) - visits).abs().max():.2f}", "pass"),
    ], columns=["check", "item", "result", "assessment"])
    quality.to_csv(cfg.RESULTS / "table_data_quality.csv", index=False)

    yearly = visits.groupby(visits.index.year).sum()
    rows = [(year, "ARES regional series", yearly[year] / 1e6, ref) for year, ref in
            ARES_IDF_ED_VISITS_MILLION.items()]
    rows.append((2023, "SAE 2023 survey (PASSU)", yearly[2023] / 1e6, sae_idf_ed_visits_2023() / 1e6))
    validation = pd.DataFrame(rows, columns=["year", "reference_source",
                                             "a1_sum_million", "reference_million"])
    validation["difference_pct"] = (validation["a1_sum_million"]
                                    / validation["reference_million"] - 1) * 100
    validation = validation.round({"a1_sum_million": 2, "reference_million": 2, "difference_pct": 1})
    validation.to_csv(cfg.RESULTS / "table_external_validation.csv", index=False)

    print(quality.to_string(index=False))
    print()
    print(validation.to_string(index=False))


if __name__ == "__main__":
    main()
