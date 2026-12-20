"""Step 3 - Descriptive analysis: level, COVID-19 effect, seasonal and weekly patterns.

The patterns found here motivate the forecasting model (weekday, month and holiday inputs)
and the bed-sharing question (a fixed bed split cannot follow a demand that varies).
Recent patterns use 2022-2023, i.e. demand after the COVID-19 period.

Outputs
    results/table_demand_patterns.csv       key figures quoted in the report
    results/table_mean_by_year.csv
    results/table_mean_by_month_2022_2023.csv
    results/table_mean_by_weekday_2022_2023.csv
    figures/fig1_daily_series.png
    figures/fig2_demand_patterns.png
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

import config as cfg

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def compute_patterns(df: pd.DataFrame) -> dict[str, pd.Series | pd.DataFrame]:
    """Mean daily visits by year, by month and by weekday, plus headline figures."""
    recent = df[df.index.year >= 2022]
    by_year = df.groupby(df.index.year)["visits"].mean()
    by_month = recent.groupby("month")["visits"].mean()
    by_weekday = recent.groupby("weekday")["visits"].mean()

    headline = pd.Series({
        "mean_visits_per_day_2023": df.loc["2023", "visits"].mean(),
        "mean_visits_per_day_2019": by_year[2019],
        "covid_drop_2020_vs_2019_pct": (by_year[2020] / by_year[2019] - 1) * 100,
        "level_2023_vs_2019_pct": (by_year[2023] / by_year[2019] - 1) * 100,
        "lowest_month_2022_2023": MONTHS[by_month.idxmin() - 1],
        "lowest_month_mean": by_month.min(),
        "highest_month_2022_2023": MONTHS[by_month.idxmax() - 1],
        "highest_month_mean": by_month.max(),
        "highest_vs_lowest_month_pct": (by_month.max() / by_month.min() - 1) * 100,
        "monday_vs_other_days_pct": (by_weekday.iloc[0] / by_weekday.iloc[1:].mean() - 1) * 100,
        "sunday_vs_mean_pct": (by_weekday.iloc[6] / by_weekday.mean() - 1) * 100,
        "holiday_vs_same_weekday_pct": holiday_effect(df),
    })
    return {"by_year": by_year, "by_month": by_month, "by_weekday": by_weekday, "headline": headline}


def holiday_effect(df: pd.DataFrame) -> float:
    """Mean change on public holidays compared with the same weekday one week earlier (outside COVID-19)."""
    normal = df[df["covid_period"] == 0]
    lag7 = df["visits"].shift(7).reindex(normal.index)
    holiday = normal["holiday"] == 1
    return float((normal.loc[holiday, "visits"] / lag7[holiday] - 1).mean() * 100)


def figure_daily_series(df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(10, 3.8))
    ax.axvspan(pd.Timestamp(cfg.COVID_START), pd.Timestamp(cfg.COVID_END), color=cfg.COLORS["alert"], alpha=0.07)
    ax.axvspan(pd.Timestamp(f"{cfg.TEST_YEAR}-01-01"), pd.Timestamp(cfg.END_DATE), color=cfg.COLORS["primary"], alpha=0.06)
    ax.plot(df.index, df["visits"], lw=0.35, color=cfg.COLORS["light"], label="Daily value")
    ax.plot(df.index, df["visits"].rolling(7, center=True).mean(), lw=1.2, color=cfg.COLORS["primary"],
            label="7-day moving average")
    ax.text(pd.Timestamp("2020-03-15"), 16700, "COVID-19 period\n(excluded from training)", fontsize=8.5,
            color=cfg.COLORS["alert"], va="top")
    ax.text(pd.Timestamp("2023-01-20"), 16700, "Test year", fontsize=8.5, color=cfg.COLORS["primary"], va="top")
    ax.set_ylim(5000, 17000)
    ax.yaxis.set_major_formatter(cfg.thousands_formatter())
    ax.set_ylabel("ED visits per day")
    ax.set_title("Daily emergency department visits in Île-de-France, 2017–2023")
    ax.legend(loc="lower left", ncol=1, fontsize=8.5)
    cfg.save_figure(fig, "fig1_daily_series.png")


def figure_patterns(p: dict) -> None:
    by_year, by_month, by_weekday = p["by_year"], p["by_month"], p["by_weekday"]
    fig, ax = plt.subplots(1, 3, figsize=(11.5, 3.6), gridspec_kw={"width_ratios": [7, 12, 7]})

    colors = [cfg.COLORS["alert"] if y == 2020 else cfg.COLORS["neutral"] for y in by_year.index]
    ax[0].bar(by_year.index.astype(str), by_year.values, color=colors)
    ax[0].set_title("(a) Mean per year")
    ax[0].tick_params(axis="x", rotation=45)
    ax[0].set_ylim(0, 14000)

    ax[1].plot(range(1, 13), by_month.values, color=cfg.COLORS["primary"], marker="o", ms=4, lw=1.6)
    ax[1].set_xticks(range(1, 13), [m[0] for m in MONTHS])
    ax[1].set_title("(b) Mean per month*")
    ax[1].set_ylim(9000, 13500)
    for month, offset in ((by_month.idxmin(), (-25, -16)), (by_month.idxmax(), (-45, 8))):
        ax[1].annotate(f"{by_month[month]:,.0f}", (month, by_month[month]), textcoords="offset points",
                       xytext=offset, fontsize=8)

    ax[2].bar(WEEKDAYS, by_weekday.values, color=[cfg.COLORS["primary"]] + [cfg.COLORS["neutral"]] * 6)
    ax[2].text(0, by_weekday.iloc[0] + 200, f"+{p['headline']['monday_vs_other_days_pct']:.0f}%", ha="center",
               fontsize=8.5, color=cfg.COLORS["primary"], fontweight="bold")
    ax[2].set_title("(c) Mean per weekday*")
    ax[2].set_ylim(0, 14000)

    for axis in ax:
        axis.yaxis.set_major_formatter(cfg.thousands_formatter())
    ax[0].set_ylabel("ED visits per day")
    fig.suptitle("Demand fell in 2020, is lowest in August and peaks every Monday   (* 2022–2023)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    cfg.save_figure(fig, "fig2_demand_patterns.png")


def main() -> None:
    cfg.apply_style()
    df = cfg.load_daily_series()
    p = compute_patterns(df)

    p["by_year"].rename("mean_visits_per_day").round(0).to_csv(cfg.RESULTS / "table_mean_by_year.csv", index_label="year")
    by_month = p["by_month"].rename("mean_visits_per_day").round(0).to_frame()
    by_month.index = MONTHS
    by_month.to_csv(cfg.RESULTS / "table_mean_by_month_2022_2023.csv", index_label="month")
    by_wd = p["by_weekday"].rename("mean_visits_per_day").round(0).to_frame()
    by_wd.index = WEEKDAYS
    by_wd.to_csv(cfg.RESULTS / "table_mean_by_weekday_2022_2023.csv", index_label="weekday")
    headline = p["headline"].apply(lambda v: round(v, 1) if isinstance(v, float) else v)
    headline.to_csv(cfg.RESULTS / "table_demand_patterns.csv", header=["value"], index_label="indicator")

    figure_daily_series(df)
    figure_patterns(p)
    print(headline.to_string())


if __name__ == "__main__":
    main()
