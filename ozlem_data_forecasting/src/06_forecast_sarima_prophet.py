"""Step 6 - Benchmark of SARIMA and Prophet against the regression model and the baseline.

The set-up is identical to step 5, so all four models are compared on exactly the same task:
every day of 2023, forecast the next 1-7 days with the information available on that day.

Models
    SARIMA   Seasonal ARIMA with a weekly season (s = 7) and external regressors (SARIMAX):
             public holiday, day before and day after a holiday, and three pairs of yearly
             Fourier terms for the annual cycle. The COVID-19 period is set to missing: the
             state-space (Kalman filter) estimation handles gaps without distorting the model.
             Four candidate orders are fitted on 2017-2022 and the lowest AIC is kept. The
             parameters are then frozen and the model is run through 2023, producing a 1-7 day
             forecast from every origin with only past data (rolling origin, no re-estimation).
    Prophet  Additive model (Taylor & Letham, 2018): piecewise-linear trend + weekly and yearly
             seasonality + French public holidays, fitted on 2017-2022 without COVID-19.
             Prophet does not use recent observations, so its forecast for a given day does not
             depend on the origin: its error is the same at every horizon.

Requirements
    statsmodels and prophet (pip install statsmodels prophet). On computers where Windows
    Smart App Control blocks these libraries, run the Colab notebook in notebooks/ instead.

Inputs
    data/processed/idf_daily_ed_visits.csv               (step 1)
    results/forecast_regression_by_horizon.csv           (step 5)
Outputs
    results/forecast_model_comparison.csv
    results/sarima_model_selection.csv
    data/processed/forecasts_2023_sarima.csv
    figures/fig6_model_comparison.png
"""
from __future__ import annotations

import warnings

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config as cfg

warnings.filterwarnings("ignore")

SARIMA_CANDIDATES = [((1, 0, 1), (0, 1, 1, 7)), ((2, 0, 1), (0, 1, 1, 7)),
                     ((1, 0, 1), (1, 1, 1, 7)), ((1, 0, 0), (0, 1, 1, 7))]


def mae(actual, forecast) -> float:
    return float(np.mean(np.abs(np.asarray(actual) - np.asarray(forecast))))


def mape(actual, forecast) -> float:
    actual, forecast = np.asarray(actual), np.asarray(forecast)
    return float(np.mean(np.abs(actual - forecast) / actual) * 100)


def exogenous_inputs(df: pd.DataFrame) -> pd.DataFrame:
    """Holiday indicators and yearly Fourier terms (known in advance for any date)."""
    day_of_year = df.index.day_of_year.to_numpy()
    exog = df[["holiday", "day_after_holiday", "day_before_holiday"]].astype(float).copy()
    for k in range(1, 4):
        exog[f"sin_{k}"] = np.sin(2 * np.pi * k * day_of_year / 365.25)
        exog[f"cos_{k}"] = np.cos(2 * np.pi * k * day_of_year / 365.25)
    return exog


def run_sarima(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    y = df["visits"].where(df["covid_period"] == 0)          # COVID-19 period -> missing
    exog = exogenous_inputs(df)
    y_train, x_train = y[:cfg.TRAIN_END], exog[:cfg.TRAIN_END]

    selection, best = [], None
    for order, seasonal in SARIMA_CANDIDATES:
        fit = SARIMAX(y_train, exog=x_train, order=order, seasonal_order=seasonal).fit(disp=False, maxiter=200)
        selection.append({"order": str(order), "seasonal_order": str(seasonal), "AIC": round(fit.aic, 1)})
        print(f"  SARIMA{order}x{seasonal}: AIC = {fit.aic:,.1f}")
        if best is None or fit.aic < best[2].aic:
            best = (order, seasonal, fit)
    order, seasonal, fit = best
    selection = pd.DataFrame(selection)
    selection["selected"] = (selection["order"] == str(order)) & (selection["seasonal_order"] == str(seasonal))
    print(f"  Selected: SARIMA{order}x{seasonal}")

    # Run the frozen model through the whole series and forecast 1-7 days from every origin.
    full = SARIMAX(y, exog=exog, order=order, seasonal_order=seasonal).filter(fit.params)
    test_dates = df.index[df.index.year == cfg.TEST_YEAR]
    first, last = df.index.get_loc(test_dates[0]) - 7, df.index.get_loc(test_dates[-1])
    alpha = 1 - cfg.INTERVAL_LEVEL
    rows = []
    for origin in range(first, last):
        end = min(origin + 7, len(df) - 1)
        prediction = full.get_prediction(start=origin + 1, end=end, dynamic=0)
        mean, interval = prediction.predicted_mean, prediction.conf_int(alpha=alpha)
        for h in range(1, end - origin + 1):
            target = df.index[origin + h]
            if target.year == cfg.TEST_YEAR:
                rows.append({"forecast_origin": df.index[origin], "target_date": target, "horizon_days": h,
                             "forecast": mean.iloc[h - 1], "lower_90": interval.iloc[h - 1, 0],
                             "upper_90": interval.iloc[h - 1, 1], "observed": df.loc[target, "visits"]})
    return pd.DataFrame(rows), selection


def run_prophet(df: pd.DataFrame) -> pd.DataFrame:
    from prophet import Prophet

    train = df[(df.index <= cfg.TRAIN_END) & (df["covid_period"] == 0)]
    model = Prophet(weekly_seasonality=True, yearly_seasonality=True, daily_seasonality=False,
                    interval_width=cfg.INTERVAL_LEVEL)
    model.add_country_holidays(country_name="FR")
    model.fit(pd.DataFrame({"ds": train.index, "y": train["visits"].to_numpy()}))
    test = df[df.index.year == cfg.TEST_YEAR]
    np.random.seed(2023)                              # reproducible uncertainty intervals
    forecast = model.predict(pd.DataFrame({"ds": test.index}))
    return pd.DataFrame({"target_date": test.index, "forecast": forecast["yhat"].to_numpy(),
                         "lower_90": forecast["yhat_lower"].to_numpy(), "upper_90": forecast["yhat_upper"].to_numpy(),
                         "observed": test["visits"].to_numpy()})


def scores(frame: pd.DataFrame) -> tuple[float, float, float, float]:
    """MAE, MAPE, interval coverage and bias (mean forecast minus observed; > 0 = over-forecast)."""
    inside = (frame["observed"] >= frame["lower_90"]) & (frame["observed"] <= frame["upper_90"])
    bias = float((frame["forecast"] - frame["observed"]).mean())
    return mae(frame["observed"], frame["forecast"]), mape(frame["observed"], frame["forecast"]), inside.mean() * 100, bias


def figure_comparison(table: pd.DataFrame, models: list[tuple[str, str, str]]) -> None:
    horizons = table.index.to_numpy()
    width = 0.8 / len(models)
    fig, ax = plt.subplots(figsize=(9, 3.9))
    for i, (column, label, color) in enumerate(models):
        ax.bar(horizons - 0.4 + width / 2 + i * width, table[column], width=width, color=color, label=label)
    ax.set_xticks(horizons)
    ax.set(xlabel="Forecast horizon (days ahead)", ylabel="Mean absolute error\n(ED visits per day)",
           ylim=(0, max(700, table[[m[0] for m in models]].to_numpy().max() * 1.15)))
    ax.set_title("Forecast error of the four models by horizon (test year 2023)")
    ax.legend(loc="upper left", ncol=len(models), fontsize=8.5)
    cfg.save_figure(fig, "fig6_model_comparison.png")


def main() -> None:
    cfg.apply_style()
    df = cfg.load_daily_series().asfreq("D")      # explicit daily frequency for statsmodels
    regression = pd.read_csv(cfg.RESULTS / "forecast_regression_by_horizon.csv", index_col="horizon_days")

    print("Fitting SARIMA ...")
    sarima, selection = run_sarima(df)
    selection.to_csv(cfg.RESULTS / "sarima_model_selection.csv", index=False)
    sarima.round({"forecast": 1, "lower_90": 1, "upper_90": 1}).to_csv(
        cfg.DATA_PROCESSED / "forecasts_2023_sarima.csv", index=False)

    prophet = None
    try:
        print("Fitting Prophet ...")
        prophet = run_prophet(df)
        prophet_mae, prophet_mape, prophet_cover, prophet_bias = scores(prophet)
    except ImportError:
        print("  Prophet is not installed (pip install prophet): skipped.")

    rows = []
    for h in cfg.HORIZONS:
        s_mae, s_mape, s_cover, s_bias = scores(sarima[sarima["horizon_days"] == h])
        row = {"horizon_days": h,
               "MAE_baseline": regression.loc[h, "MAE_baseline"],
               "MAE_regression": regression.loc[h, "MAE_regression"],
               "MAE_SARIMA": s_mae, "MAPE_SARIMA_pct": s_mape, "interval90_coverage_SARIMA_pct": s_cover, "bias_SARIMA": s_bias}
        if prophet is not None:
            row.update({"MAE_Prophet": prophet_mae, "MAPE_Prophet_pct": prophet_mape,
                        "interval90_coverage_Prophet_pct": prophet_cover, "bias_Prophet": prophet_bias})
        rows.append(row)
    table = pd.DataFrame(rows).set_index("horizon_days")
    mae_columns = [c for c in table.columns if c.startswith("MAE_")]
    table["best_model"] = table[mae_columns].idxmin(axis=1).str.replace("MAE_", "")
    output = table.copy()
    output.loc["average_1to7"] = table[mae_columns + [c for c in table.columns if c.startswith(("MAPE", "interval", "bias"))]].mean()
    output.loc["average_1to7", "best_model"] = output.loc["average_1to7", mae_columns].astype(float).idxmin().replace("MAE_", "")
    output.round(1).to_csv(cfg.RESULTS / "forecast_model_comparison.csv")

    models = [("MAE_baseline", "Baseline (same day last week)", cfg.COLORS["neutral"]),
              ("MAE_regression", "Regression", cfg.COLORS["primary"]),
              ("MAE_SARIMA", "SARIMA", cfg.COLORS["secondary"])]
    if prophet is not None:
        models.append(("MAE_Prophet", "Prophet", cfg.COLORS["tertiary"]))
    figure_comparison(table, models)
    print(output.round(1).to_string())


if __name__ == "__main__":
    main()
