# Group 9 – Data and Forecasting Component

**Project:** Hospital capacity dashboard with forecasting, visual simulation and gamification
**Component owner:** Özlem Yılmaz · **Simulation and game:** Noor Tounna Mouna
**Area:** Île-de-France (départements 75, 77, 78, 91, 92, 93, 94, 95) · **Period:** 2017–2023

This folder contains everything for the data and forecasting part of the project:
- validated open data,
- the analysis code,
- the figures and result tables,
- the inputs for the simulation,
- a technical report.

---

## 1. Key results

| Topic | Result |
|---|---|
| Demand | ≈ 11,400 ED visits per day in 2023. Mondays are +13.8% busier than the other days. The winter peak is +30% above August. |
| Data quality | 2,556 consecutive days with no missing values. Yearly totals agree with ARES and SAE within ±1.1%. |
| Capacity (2023) | 20,084 medicine beds at 85% occupancy, 8,395 surgery beds at 56% occupancy. Mean length of stay: 6.3 days (medicine) and 3.9 days (surgery). |
| ED admissions | 13.2% of ED visits are admitted (lower bound 9.6%), ≈ 1,520 admissions per day. |
| Best forecast | SARIMA(1,0,1)×(1,1,1,7): average 1–7-day error of 437 visits per day (3.9%), **−21%** against the baseline "same day last week" (550). |
| Other models | Regression: 486 (−12%). Prophet: 1,226 (over-forecasts 2023 by ≈ 1,200 visits per day). |

## 2. Folder structure

```
Ozlem_Data_and_Forecasting/
├── README.md                     this file
├── requirements.txt              Python packages
├── data/
│   ├── raw/                      original downloads, never modified
│   │   ├── drees_ed_visits_idf_by_departement.csv   A1, daily ED visits by département
│   │   └── sae_2023/             A2, SAE 2023 tables ID, MCO and URGENCES2
│   └── processed/                clean files, ready for the simulation  ← used by Noor
├── src/                          Python code, run in numerical order
├── notebooks/                    Google Colab notebook for step 6
├── figures/                      report-ready figures (PNG, 300 dpi)
├── results/                      result tables (CSV)
└── report/                       technical report (Word)
```

## 3. Inputs for the simulation (`data/processed/`)

| File | Content | How to use it |
|---|---|---|
| `idf_daily_ed_visits.csv` | One row per day, 2017–2023. Columns: `visits`, `weekday` (0 = Monday), `month`, `holiday`, `day_after_holiday`, `day_before_holiday`, `covid_period`. | Real daily arrivals: these replace the random arrivals in the simulation. For a single virtual hospital, divide `visits` by 122. |
| `idf_capacity_parameters_2023.csv` | Beds, length of stay, occupancy and ED admission rate. Values are given for Île-de-France and France, each with its SAE formula. | Fixed parameters of the patient flow. |
| `forecasts_2023_sarima.csv` | Every 2023 forecast from the best model. Columns: `forecast_origin`, `target_date`, `horizon_days` (1–7), `forecast`, `lower_90`, `upper_90`, `observed`. | Input for strategy S2 (forecast-driven bed transfer). `upper_90` gives a cautious scenario. |
| `forecasts_2023_regression.csv` | The same information for the regression model, plus the baseline. | Alternative or comparison. |

**Scaling to one hospital:** `results/table_virtual_hospital.csv` divides the region by its 122 ED units. A typical hospital then has:
- ≈ 95 ED visits per day,
- ≈ 12.5 ED admissions per day,
- ≈ 165 medicine beds,
- ≈ 69 surgery beds,
- ≈ 9.5 planned surgical stays per day.

## 4. How to run

**Option A – on a computer (Python 3.10 or later):**

```bash
pip install -r requirements.txt
cd src
python run_all.py
```

`run_all.py` runs all the steps in order and rebuilds every file in `data/processed/`, `results/`, `figures/` and `report/`.
- **Step 1** reuses the raw file in `data/raw/`. To download it again from the DREES API, run `python 01_extract_drees_ed_visits.py --refresh`.
- **If statsmodels/prophet are missing or blocked** (for example by Windows Smart App Control), step 6 and the report are skipped. In that case, use option B.

**Option B – Google Colab (step 6 only, no installation):**
1. Open https://colab.research.google.com and choose **File → Upload notebook**.
2. Select `notebooks/Group9_step6_SARIMA_Prophet_colab.ipynb`.
3. Choose **Runtime → Run all** and wait about 3–5 minutes.

The notebook already contains its code and data, so no upload is needed. The last cell downloads `step6_output.zip`. Unzip it into this folder; its subfolders match the folder structure.

## 5. Pipeline

| Step | Script | What it does | Main outputs |
|---|---|---|---|
| – | `config.py` | Shared settings: area, periods, holidays, file paths and figure style. | – |
| 1 | `01_extract_drees_ed_visits.py` | ETL: downloads A1 from the DREES API, checks it, sums the départements and adds calendar variables. | `data/processed/idf_daily_ed_visits.csv` |
| 2 | `02_data_quality_checks.py` | Checks completeness, validity, plausibility and the transfer. Compares yearly totals with ARES and SAE. | `results/table_data_quality.csv`, `results/table_external_validation.csv` |
| 3 | `03_descriptive_analysis.py` | Describes level, COVID-19 effect, seasonality, weekly cycle and holiday effect. | Figures 1–2, `results/table_demand_patterns.csv` |
| 4 | `04_capacity_parameters.py` | Computes beds, length of stay, occupancy and admission rate from SAE 2023, and the virtual-hospital scaling. | Figure 3, `data/processed/idf_capacity_parameters_2023.csv` |
| 5 | `05_forecast_regression.py` | Forecasts 1–7 days ahead with the baseline and the direct regression, using rolling origins over 2023. | Figures 4–5, `results/forecast_regression_by_horizon.csv` |
| 6 | `06_forecast_sarima_prophet.py` | Fits SARIMA (order chosen by AIC) and Prophet, and compares the four models. | Figure 6, `results/forecast_model_comparison.csv` |
| – | `build_colab_notebook.py` | Rebuilds the self-contained Colab notebook. | `notebooks/…ipynb` |
| – | `build_report.py` | Builds the Word report from the result files, so the numbers always match. | `report/…docx` |

**Evaluation design used in steps 5–6:**
- Training data: 2017–2022, with the COVID-19 period (March 2020 – December 2021) removed.
- Test data: 2023, never seen during training.
- Every day of 2023, the models forecast the next 1–7 days using only the data available on that day.
- Accuracy is measured with MAE and MAPE.
- Uncertainty is shown as 90% prediction intervals, with their coverage checked on 2023.

## 6. Data sources

- **A1 – DREES:** *Séries longues corrigées du nombre de passages aux urgences 2017 à 2023*, dataset `series_longues_passages_urgences_2017_2023` on data.drees.solidarites-sante.gouv.fr. The values are corrected estimates calibrated on SAE, not raw counts.
- **A2 – DREES:** *SAE 2023 – Bases statistiques* (dataset `708_bases-statistiques-sae`). The tables used are `ID`, `MCO` and `URGENCES2`. The files are Latin-1 encoded and semicolon-separated.
- **A3 – DREES:** *ARES regional series 2013–2021*, used only to validate the 2019 and 2021 totals.

## 7. Limitations

- The data are regional, not from one hospital.
- Only daily totals are available: no arrival times or triage levels.
- Capacity parameters are annual averages.
- 44 ED units do not report admissions.
- There is only one test year (2023).

Section 9 of the report gives the full list.

## 8. Use of AI tools

An AI assistant (Claude, Anthropic) helped write and document the code, produce the figures and draft the technical report. The group checked the data and the results. The final report must be written by the group in its own words.
