"""Shared configuration for the data and forecasting part of the Group 9 project.

Every script in ``src/`` imports this module, so study-wide choices (area, periods,
calendar, file locations and figure style) are defined once and used consistently.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

# --------------------------------------------------------------------------------------
# File locations (relative to the project root, so the folder can be moved or shared)
# --------------------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
SAE_DIR = DATA_RAW / "sae_2023"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"

for _folder in (DATA_RAW, DATA_PROCESSED, RESULTS, FIGURES):
    _folder.mkdir(parents=True, exist_ok=True)

RAW_ED_FILE = DATA_RAW / "drees_ed_visits_idf_by_departement.csv"
DAILY_FILE = DATA_PROCESSED / "idf_daily_ed_visits.csv"
CAPACITY_FILE = DATA_PROCESSED / "idf_capacity_parameters_2023.csv"

# --------------------------------------------------------------------------------------
# Study area and periods
# --------------------------------------------------------------------------------------
# Ile-de-France region = Paris (75) and the seven surrounding departements.
IDF_DEPARTEMENTS = ["75", "77", "78", "91", "92", "93", "94", "95"]

START_DATE = "2017-01-01"
END_DATE = "2023-12-31"
EXPECTED_DAYS = 2556                      # 2017-2023 inclusive

# COVID-19 period: demand was abnormal, so it is excluded from model training.
COVID_START, COVID_END = "2020-03-01", "2021-12-31"

TRAIN_END = "2022-12-31"                  # training: 2017-2022 (COVID-19 period removed)
TEST_YEAR = 2023                          # hold-out test year, never seen by the models
HORIZONS = range(1, 8)                    # forecast 1 to 7 days ahead
INTERVAL_LEVEL = 0.90                     # nominal coverage of prediction intervals

# --------------------------------------------------------------------------------------
# DREES open-data API (dataset A1: corrected daily ED visits by departement)
# --------------------------------------------------------------------------------------
DREES_DATASET = "series_longues_passages_urgences_2017_2023"
DREES_EXPORT_URL = (
    "https://data.drees.solidarites-sante.gouv.fr/api/explore/v2.1/catalog/datasets/"
    f"{DREES_DATASET}/exports/csv"
)

# --------------------------------------------------------------------------------------
# French public holidays (fixed dates + Easter-based dates)
# --------------------------------------------------------------------------------------
FIXED_HOLIDAYS = ["01-01", "05-01", "05-08", "07-14", "08-15", "11-01", "11-11", "12-25"]


def easter_sunday(year: int) -> dt.date:
    """Return the date of Easter Sunday (Anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(year, month, day)


def french_public_holidays(first_year: int = 2017, last_year: int = 2024) -> set[pd.Timestamp]:
    """All French public holidays (metropolitan France) between two years, inclusive."""
    days: set[pd.Timestamp] = set()
    for year in range(first_year, last_year + 1):
        days |= {pd.Timestamp(f"{year}-{md}") for md in FIXED_HOLIDAYS}
        easter = pd.Timestamp(easter_sunday(year))
        # Easter Monday, Ascension Day, Whit Monday
        days |= {easter + pd.Timedelta(days=n) for n in (1, 39, 50)}
    return days


def load_daily_series() -> pd.DataFrame:
    """Load the processed daily series created by ``01_extract_drees_ed_visits.py``."""
    df = pd.read_csv(DAILY_FILE, parse_dates=["date"], index_col="date")
    if len(df) != EXPECTED_DAYS:
        raise ValueError(f"Expected {EXPECTED_DAYS} days, found {len(df)}.")
    return df


def read_sae_table(name: str) -> pd.DataFrame:
    """Read one SAE 2023 table (semicolon-separated, Latin-1 encoded) with an upper-case FI key.

    The département of each hospital is attached from the ID table, so every table can be
    filtered to Île-de-France directly.
    """
    def _read(table: str) -> pd.DataFrame:
        frame = pd.read_csv(SAE_DIR / f"{table}_2023r.csv", sep=";", encoding="latin-1",
                            dtype=str, keep_default_na=False)
        frame.columns = [c.upper() for c in frame.columns]
        return frame

    table = _read(name)
    departement = _read("ID").set_index("FI")["DEP"]
    table["DEP"] = table["FI"].map(departement)
    for column in table.columns:
        if column not in {"BOR", "AN", "FI", "RS", "FI_EJ", "DEP", "URG", "SAO", "STATUT"}:
            table[column] = pd.to_numeric(table[column].str.replace(",", "."), errors="coerce")
    return table


# --------------------------------------------------------------------------------------
# Figure style: one consistent, report-ready look for all figures
# --------------------------------------------------------------------------------------
COLORS = {
    "primary": "#1f5fa8",     # our model / main series
    "secondary": "#e08a2c",   # second model (SARIMA)
    "tertiary": "#5b9e5b",    # third model (Prophet)
    "neutral": "#a6a6a6",     # baseline / reference
    "light": "#d9d9d9",
    "alert": "#b8433f",       # COVID-19 period, negative change
    "text": "#333333",
}

SOURCE_A1 = ("Source: DREES, corrected daily ED visits 2017–2023, Île-de-France "
             "(départements 75, 77, 78, 91, 92, 93, 94, 95); own calculation.")
SOURCE_SAE = "Source: DREES, SAE 2023 statistical base (tables ID, MCO, URGENCES2); own calculation."


def apply_style() -> None:
    """Set the shared matplotlib style."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#555555", "axes.labelcolor": COLORS["text"],
        "xtick.color": COLORS["text"], "ytick.color": COLORS["text"],
        "axes.grid": True, "grid.color": "#eeeeee", "grid.linewidth": 0.8, "axes.axisbelow": True,
        "legend.frameon": False, "savefig.dpi": 300,
    })


def save_figure(fig, name: str, source: str = SOURCE_A1) -> Path:
    """Add the source line and save a figure as a 300-dpi PNG in ``figures/``."""
    import matplotlib.pyplot as plt

    fig.text(0.01, -0.03, source, fontsize=7.5, color="#666666", ha="left", va="top")
    path = FIGURES / name
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def thousands_formatter():
    """Axis formatter with thousands separators (e.g. 12,000)."""
    from matplotlib.ticker import FuncFormatter

    return FuncFormatter(lambda value, _pos: f"{value:,.0f}")
