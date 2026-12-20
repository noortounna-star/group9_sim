"""Step 5 - Seven-day forecast of daily ED visits: seasonal naive baseline vs. direct regression.

Forecasting task
    Every day of the test year (2023), the manager forecasts the number of ED visits for each
    of the next 7 days, using only information available on that day (the forecast origin).

Models
    Baseline   "Same day last week" (seasonal naive): the forecast for a target day is the
               value observed 7 days earlier. Simple, transparent and hard to beat.
    Regression Direct multi-horizon linear regression: one ordinary least-squares model per
               horizon h = 1..7. Inputs for a target day t (all known at the origin t - h):
                 - last observed value (t - h)
                 - same weekday one and two weeks earlier (t - 7, t - 14)
                 - weekday and month of t (dummy variables)
                 - public holiday on t, on the day before and on the day after
               For h = 7 the value t - h equals t - 7, so the inputs overlap.

Training and evaluation
    Training: 2017-2022, COVID-19 period (Mar 2020 - Dec 2021) removed. Test: 2023 (unseen).
    Accuracy: MAE (mean absolute error, ED visits per day) and MAPE (%).
    Uncertainty: 90% prediction interval from the 5th and 95th percentiles of the training
    residuals (empirical, no normality assumption); coverage is checked on 2023.

Outputs
    results/forecast_regression_by_horizon.csv
    results/forecast_summary.csv
    data/processed/forecasts_2023_regression.csv   every 2023 forecast (input for strategy S2)
    figures/fig4_error_by_horizon.png
    figures/fig5_forecast_example.png
"""
from __future__ import annotations

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config as cfg

EXAMPLE_ORIGIN = pd.Timestamp("2023-12-17")    # Sunday before Christmas week


def add_lags(df: pd.DataFrame) -> pd.DataFrame:
    """Add lagged values used as model inputs."""
    df = df.copy()
    df["lag7"] = df["visits"].shift(7)
    df["lag14"] = df["visits"].shift(14)
    for h in cfg.HORIZONS:
        df[f"last_{h}"] = df["visits"].shift(h)
    return df


def design_matrix(d: pd.DataFrame, h: int) -> np.ndarray:
    """Model inputs for horizon h (intercept, lags, holidays, weekday and month dummies)."""
    columns = [np.ones(len(d)), d[f"last_{h}"], d["lag7"], d["lag14"],
               d["holiday"], d["day_after_holiday"], d["day_before_holiday"]]
    columns += [(d["weekday"] == w).astype(float) for w in range(1, 7)]   # Monday = reference
    columns += [(d["month"] == m).astype(float) for m in range(2, 13)]    # January = reference
    return np.column_stack(columns).astype(float)


def mae(actual, forecast) -> float:
    return float(np.mean(np.abs(np.asarray(actual) - np.asarray(forecast))))


def mape(actual, forecast) -> float:
    actual, forecast = np.asarray(actual), np.asarray(forecast)
    return float(np.mean(np.abs(actual - forecast) / actual) * 100)


def fit_and_evaluate(df: pd.DataFrame):
    train = df[(df.index <= cfg.TRAIN_END) & (df["covid_period"] == 0)].dropna()
    test = df[df.index.year == cfg.TEST_YEAR]
    q_low, q_high = (1 - cfg.INTERVAL_LEVEL) / 2, 1 - (1 - cfg.INTERVAL_LEVEL) / 2

    models, rows, forecasts = {}, [], []
    for h in cfg.HORIZONS:
        X, y = design_matrix(train, h), train["visits"].to_numpy()
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        low, high = np.quantile(y - X @ beta, [q_low, q_high])
        models[h] = (beta, low, high)

        pred = design_matrix(test, h) @ beta
        inside = (test["visits"] >= pred + low) & (test["visits"] <= pred + high)
        rows.append({
            "horizon_days": h,
            "MAE_baseline": mae(test["visits"], test["lag7"]),
            "MAE_regression": mae(test["visits"], pred),
            "MAPE_baseline_pct": mape(test["visits"], test["lag7"]),
            "MAPE_regression_pct": mape(test["visits"], pred),
            "interval90_coverage_pct": inside.mean() * 100,
        })
        forecasts.append(pd.DataFrame({
            "forecast_origin": test.index - pd.Timedelta(days=h), "target_date": test.index,
            "horizon_days": h, "forecast": pred, "lower_90": pred + low, "upper_90": pred + high,
            "baseline_same_day_last_week": test["lag7"].to_numpy(), "observed": test["visits"].to_numpy(),
        }))

    results = pd.DataFrame(rows).set_index("horizon_days")
    results["error_change_pct"] = (results["MAE_regression"] / results["MAE_baseline"] - 1) * 100
    forecasts = pd.concat(forecasts).sort_values(["forecast_origin", "horizon_days"])
    return models, results, forecasts


def figure_error_by_horizon(results: pd.DataFrame, avg_change: float) -> None:
    fig, ax = plt.subplots(figsize=(8, 3.8))
    h = results.index.to_numpy()
    ax.bar(h - 0.2, results["MAE_baseline"], width=0.38, color=cfg.COLORS["neutral"],
           label="Baseline: same day last week")
    ax.bar(h + 0.2, results["MAE_regression"], width=0.38, color=cfg.COLORS["primary"], label="Regression model")
    for x, value, change in zip(h, results["MAE_regression"], results["error_change_pct"]):
        ax.text(x + 0.2, value + 10, f"{change:+.0f}%", ha="center", fontsize=8, fontweight="bold",
                color=cfg.COLORS["primary"] if change < 0 else cfg.COLORS["alert"])
    ax.set_xticks(h)
    ax.set(xlabel="Forecast horizon (days ahead)", ylabel="Mean absolute error\n(ED visits per day)", ylim=(0, 700))
    ax.set_title(f"The regression model makes {abs(avg_change):.0f}% fewer errors on average (test year 2023)")
    ax.legend(loc="upper left", ncol=2, fontsize=8.5)
    cfg.save_figure(fig, "fig4_error_by_horizon.png")


def figure_example(df: pd.DataFrame, forecasts: pd.DataFrame) -> None:
    example = forecasts[forecasts["forecast_origin"] == EXAMPLE_ORIGIN].set_index("target_date")
    history = df.loc[EXAMPLE_ORIGIN - pd.Timedelta(days=28):EXAMPLE_ORIGIN, "visits"]

    fig, ax = plt.subplots(figsize=(9.5, 3.8))
    ax.plot(history.index, history, color="#222222", lw=1.3, label="Observed (known at forecast time)")
    ax.plot(example.index, example["observed"], color="#222222", lw=1.3, ls=":", label="Observed afterwards")
    ax.fill_between(example.index, example["lower_90"], example["upper_90"], color=cfg.COLORS["primary"],
                    alpha=0.15, lw=0, label="90% prediction interval")
    ax.plot(example.index, example["forecast"], color=cfg.COLORS["primary"], lw=1.8, marker="o", ms=3.5,
            label="7-day forecast")
    ax.axvline(EXAMPLE_ORIGIN, color=cfg.COLORS["neutral"], lw=0.8, ls="--")
    ax.text(EXAMPLE_ORIGIN, 15300, " forecast made on\n Sunday 17 Dec 2023", fontsize=8, color="#555555", va="top")
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=0))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("Mon %d %b"))
    ax.yaxis.set_major_formatter(cfg.thousands_formatter())
    ax.set(ylabel="ED visits per day", ylim=(9500, 15500))
    ax.set_title("Example: the 7-day forecast made on Sunday 17 December 2023 for 18–24 December")
    ax.legend(loc="lower left", fontsize=8, ncol=2)
    cfg.save_figure(fig, "fig5_forecast_example.png")


def main() -> None:
    cfg.apply_style()
    df = add_lags(cfg.load_daily_series())
    _models, results, forecasts = fit_and_evaluate(df)

    avg_model, avg_base = results["MAE_regression"].mean(), results["MAE_baseline"].mean()
    avg_change = (avg_model / avg_base - 1) * 100
    results.round(1).to_csv(cfg.RESULTS / "forecast_regression_by_horizon.csv")
    pd.Series({
        "MAE_baseline_avg_1to7": avg_base, "MAE_regression_avg_1to7": avg_model,
        "error_change_avg_pct": avg_change,
        "MAPE_regression_h1_pct": results.loc[1, "MAPE_regression_pct"],
        "MAPE_regression_h7_pct": results.loc[7, "MAPE_regression_pct"],
        "interval90_coverage_avg_pct": results["interval90_coverage_pct"].mean(),
    }).round(1).to_csv(cfg.RESULTS / "forecast_summary.csv", header=["value"], index_label="indicator")
    forecasts.round({c: 1 for c in ("forecast", "lower_90", "upper_90", "baseline_same_day_last_week",
                                    "observed")}).to_csv(cfg.DATA_PROCESSED / "forecasts_2023_regression.csv", index=False)

    figure_error_by_horizon(results, avg_change)
    figure_example(df, forecasts)
    print(results.round(1).to_string())
    print(f"\nAverage MAE 1-7 days: regression {avg_model:.0f} vs baseline {avg_base:.0f} ({avg_change:+.1f}%)")


if __name__ == "__main__":
    main()
