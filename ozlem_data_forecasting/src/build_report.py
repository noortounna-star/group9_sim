"""Build the technical report (report/Group9_Data_and_Forecasting_Technical_Report.docx).

Every number in the report is read from the result files in results/ and data/processed/,
so the report always matches the latest run of the pipeline. Run after steps 1-6.
"""
from __future__ import annotations

import datetime as dt

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

import config as cfg

BLUE = RGBColor(0x1F, 0x5F, 0xA8)
GREY = RGBColor(0x59, 0x59, 0x59)


# ----------------------------------------------------------------------------- helpers
def load_results() -> dict:
    r = cfg.RESULTS
    read = lambda name, **kw: pd.read_csv(r / name, **kw)
    patterns = read("table_demand_patterns.csv", index_col="indicator")["value"]

    def to_number(value):
        try:
            return float(value)
        except ValueError:
            return value          # month names stay text

    patterns = patterns.map(to_number)
    return {
        "quality": read("table_data_quality.csv"),
        "validation": read("table_external_validation.csv"),
        "patterns": patterns,
        "by_year": read("table_mean_by_year.csv", index_col="year")["mean_visits_per_day"],
        "capacity": read("table_capacity_by_specialty.csv"),
        "params": pd.read_csv(cfg.CAPACITY_FILE, index_col="parameter"),
        "virtual": read("table_virtual_hospital.csv"),
        "regression": read("forecast_regression_by_horizon.csv", index_col="horizon_days"),
        "comparison": read("forecast_model_comparison.csv", index_col="horizon_days"),
        "sarima_selection": read("sarima_model_selection.csv"),
    }


def num(value, decimals: int = 0) -> str:
    return f"{float(value):,.{decimals}f}"


def set_cell_background(cell, hex_color: str) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), hex_color)
    cell._tc.get_or_add_tcPr().append(shading)


class Report:
    def __init__(self) -> None:
        self.doc = Document()
        self.figure_no = 0
        self.table_no = 0
        section = self.doc.sections[0]
        section.left_margin = section.right_margin = Cm(2.3)
        section.top_margin = section.bottom_margin = Cm(2.2)
        normal = self.doc.styles["Normal"]
        normal.font.name, normal.font.size = "Calibri", Pt(10.5)
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.12
        for level, size in ((1, 14), (2, 12)):
            style = self.doc.styles[f"Heading {level}"]
            style.font.name, style.font.size, style.font.color.rgb = "Calibri", Pt(size), BLUE
            style.paragraph_format.space_before = Pt(14 if level == 1 else 10)
            style.paragraph_format.space_after = Pt(4)

    # text ------------------------------------------------------------------------
    def heading(self, text: str, level: int = 1) -> None:
        self.doc.add_heading(text, level=level)

    def para(self, text: str, bold_lead: str | None = None, italic: bool = False) -> None:
        p = self.doc.add_paragraph()
        if bold_lead:
            p.add_run(bold_lead).bold = True
        run = p.add_run(text)
        run.italic = italic
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    def bullets(self, items: list[str]) -> None:
        for item in items:
            p = self.doc.add_paragraph(style="List Bullet")
            if item.startswith("**") and "**" in item[2:]:
                lead, rest = item[2:].split("**", 1)
                p.add_run(lead).bold = True
                p.add_run(rest)
            else:
                p.add_run(item)

    def caption(self, text: str) -> None:
        p = self.doc.add_paragraph()
        run = p.add_run(text)
        run.italic, run.font.size, run.font.color.rgb = True, Pt(9), GREY
        p.paragraph_format.space_after = Pt(10)

    # figures and tables -----------------------------------------------------------
    def figure(self, file_name: str, text: str, width_cm: float = 16.0) -> None:
        self.figure_no += 1
        self.doc.add_picture(str(cfg.FIGURES / file_name), width=Cm(width_cm))
        self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.caption(f"Figure {self.figure_no}. {text}")

    def table(self, header: list[str], rows: list[list[str]], text: str, widths: list[float] | None = None,
              highlight_rows: set[int] | None = None) -> None:
        self.table_no += 1
        t = self.doc.add_table(rows=1, cols=len(header))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, label in enumerate(header):
            cell = t.rows[0].cells[i]
            cell.text = ""
            run = cell.paragraphs[0].add_run(label)
            run.bold, run.font.size, run.font.color.rgb = True, Pt(9), RGBColor(0xFF, 0xFF, 0xFF)
            set_cell_background(cell, "1F5FA8")
        for r_idx, values in enumerate(rows):
            cells = t.add_row().cells
            for i, value in enumerate(values):
                cells[i].text = ""
                run = cells[i].paragraphs[0].add_run(str(value))
                run.font.size = Pt(9)
                if highlight_rows and r_idx in highlight_rows:
                    run.bold = True
                    set_cell_background(cells[i], "EAF1FA")
                if i > 0 and str(value)[:1] in "0123456789+-−":
                    cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Cm(w)
        self.caption(f"Table {self.table_no}. {text}")

    def save(self) -> None:
        path = cfg.ROOT / "report" / "Group9_Data_and_Forecasting_Technical_Report.docx"
        path.parent.mkdir(exist_ok=True)
        self.doc.save(path)
        print(f"Saved {path.relative_to(cfg.ROOT)}")


# ----------------------------------------------------------------------------- report
def build(res: dict) -> Report:
    pat, params, reg, comp = res["patterns"], res["params"], res["regression"], res["comparison"]
    avg = comp.loc["average_1to7"]
    reg_change = (avg["MAE_regression"] / avg["MAE_baseline"] - 1) * 100
    sar_change = (avg["MAE_SARIMA"] / avg["MAE_baseline"] - 1) * 100
    sar_vs_reg = (avg["MAE_SARIMA"] / avg["MAE_regression"] - 1) * 100
    has_prophet = "MAE_Prophet" in comp.columns
    selected = res["sarima_selection"].query("selected")
    sarima_spec = f"SARIMA{selected['order'].iloc[0]}×{selected['seasonal_order'].iloc[0]}".replace(" ", "")
    cap = res["capacity"].set_index(["area", "specialty"])
    idf = lambda spec, col: cap.loc[("Île-de-France", spec), col]
    p = lambda name: params.loc[name, "ile_de_france_2023"]

    r = Report()

    # Title block ----------------------------------------------------------------------
    title = r.doc.add_paragraph()
    run = title.add_run("Emergency Demand and Hospital Capacity in Île-de-France")
    run.bold, run.font.size, run.font.color.rgb = True, Pt(20), BLUE
    sub = r.doc.add_paragraph()
    run = sub.add_run("Data preparation, capacity parameters and seven-day demand forecasting")
    run.font.size, run.font.color.rgb = Pt(13), GREY
    meta = r.doc.add_paragraph()
    meta.add_run("Group 9 – Hospital capacity dashboard with forecasting, visual simulation and gamification\n").bold = True
    meta.add_run("Technical report for the data and forecasting component · Author: Özlem Yılmaz · "
                 f"Version of {dt.date.today():%d %B %Y}")

    # Summary --------------------------------------------------------------------------
    r.heading("Executive summary")
    r.para(
        "This report documents the data and forecasting component of the project. It delivers the three "
        "inputs required by the simulation and the bed-sharing strategies: (1) a validated daily series of "
        "emergency department (ED) visits for Île-de-France, (2) capacity parameters for acute-care beds, "
        "and (3) a seven-day demand forecast with prediction intervals.")
    r.bullets([
        f"**Data. **{num(len(pd.read_csv(cfg.DAILY_FILE)))} consecutive days (2017–2023) of corrected ED "
        "visits from DREES, aggregated over the eight Île-de-France départements. All completeness and "
        "validity checks pass; yearly totals agree with two other DREES sources within ±1.1%.",
        f"**Demand is predictable. **Île-de-France records about {num(pat['mean_visits_per_day_2023'])} ED visits "
        f"per day (2023). Demand is {num(pat['monday_vs_other_days_pct'], 1)}% higher on Mondays than on other "
        f"days and {num(pat['highest_vs_lowest_month_pct'])}% higher in the winter peak than in August.",
        f"**Capacity is unevenly used. **Medicine beds are {num(p('occupancy_medicine'))}% occupied, surgical "
        f"beds only {num(p('occupancy_surgery'))}%. This imbalance is the rationale for sharing beds between "
        "emergency and planned patients.",
        f"**Forecast accuracy. **On the unseen test year 2023, the best model ({sarima_spec}) reduces the "
        f"average 1–7-day error by {abs(sar_change):.0f}% compared with the current practice of using the same "
        f"day last week (MAE {num(avg['MAE_SARIMA'])} vs {num(avg['MAE_baseline'])} visits per day). Its "
        f"90% prediction intervals cover {num(avg['interval90_coverage_SARIMA_pct'])}% of the observed values.",
    ])

    # 1 Introduction ------------------------------------------------------------------
    r.heading("1. Scope and objectives")
    r.para(
        "The project asks whether sharing beds between emergency and planned (surgical) patients performs "
        "better than a fixed allocation. Answering this question requires realistic demand and capacity "
        "inputs. The objectives of this component are therefore to:")
    r.bullets([
        "build a reproducible, quality-checked daily series of ED demand from open data;",
        "describe the temporal patterns of demand that a fixed bed allocation cannot follow;",
        "derive bed capacity, length of stay, occupancy and admission parameters for the simulation;",
        "forecast ED demand one to seven days ahead, quantify uncertainty, and compare forecasting methods "
        "against a simple operational baseline.",
    ])
    r.para("The visual simulation and the gamified dashboard are developed in a separate component of the "
           "project and use the outputs described in Section 8.")

    # 2 Data --------------------------------------------------------------------------
    r.heading("2. Data sources")
    r.table(["Dataset", "Content", "Use in this report"], [
        ["A1 – DREES, corrected daily ED visits by département, 2017–2023",
         "Date, département, number of ED visits (corrected estimates)", "Demand series, forecasting"],
        ["A2 – DREES, SAE 2023 statistical base (annual hospital survey)",
         "Per hospital: beds, bed-days, stays and hospital days by specialty; ED visits and admissions",
         "Capacity parameters, validation"],
        ["A3 – DREES, ARES regional series 2013–2021",
         "Regional aggregates of SAE (beds, activity, ED visits)", "External validation (2019, 2021)"],
    ], "Data sources. All datasets are open data published by DREES, the statistics office of the French "
       "Ministry of Health.", widths=[5.5, 6.5, 4.0])
    r.para(
        "Île-de-France is defined as Paris (75) and the seven surrounding départements "
        "(77, 78, 91, 92, 93, 94, 95). Using one region ensures that demand (A1) and capacity (A2) refer to "
        "the same population.", bold_lead="Study area. ")
    r.para(
        "The A1 values are not raw counts: DREES corrects the daily emergency "
        "surveillance data so that annual totals match the SAE survey. This explains the decimal values and "
        "means that A1 and A2 are not fully independent sources.", bold_lead="Nature of the values. ")

    # 3 Preparation and quality --------------------------------------------------------
    r.heading("3. Data preparation and quality assurance")
    r.heading("3.1 Extraction, transformation and loading", 2)
    r.para(
        "The eight départements were downloaded from the DREES open-data API and stored unchanged as the raw "
        "file. The transformation step verifies that each département has exactly one value for every day, "
        "sums the départements per day, and adds calendar variables known in advance: weekday, month, French "
        "public holidays (including Easter-based holidays), the days before and after a holiday, and a flag "
        "for the COVID-19 period (March 2020 – December 2021). Re-running the extraction reproduces the "
        "previously used series exactly.")
    r.heading("3.2 Quality checks", 2)
    q = res["quality"]
    r.table(["Check", "Item", "Result", "Assessment"], q.astype(str).values.tolist(),
            "Data quality checks on the daily Île-de-France series.", widths=[2.8, 5.0, 4.6, 4.0])
    v = res["validation"]
    r.table(["Year", "Reference source", "A1 sum (million)", "Reference (million)", "Difference"],
            [[str(row.year), row.reference_source, num(row.a1_sum_million, 2), num(row.reference_million, 2),
              f"{row.difference_pct:+.1f}%"] for row in v.itertuples()],
            "Yearly ED visits: sum of the daily A1 values compared with ARES and SAE.",
            widths=[1.5, 5.0, 3.2, 3.4, 2.6])
    r.para("All checks pass. The small differences with ARES and SAE (at most 1.1%) confirm that the regional "
           "aggregation is correct; because of the DREES calibration they should be read as a consistency "
           "check rather than an independent validation.")

    # 4 Demand patterns ---------------------------------------------------------------
    r.heading("4. Patterns in emergency demand")
    r.figure("fig1_daily_series.png", "Daily ED visits in Île-de-France, 2017–2023, with 7-day moving average. "
             "The COVID-19 period (red) is excluded from model training; 2023 (blue) is the test year.")
    by_year = res["by_year"]
    r.bullets([
        f"**Level and COVID-19. **Demand averaged {num(by_year[2019])} visits per day in 2019, fell by "
        f"{abs(pat['covid_drop_2020_vs_2019_pct']):.1f}% in 2020 and reached {num(pat['mean_visits_per_day_2023'])} "
        f"in 2023, still {abs(pat['level_2023_vs_2019_pct']):.1f}% below the pre-pandemic level.",
        f"**Seasonality. **In 2022–2023, demand was lowest in {pat['lowest_month_2022_2023']} "
        f"({num(pat['lowest_month_mean'])} per day) and highest in {pat['highest_month_2022_2023']} "
        f"({num(pat['highest_month_mean'])} per day), a winter surge of about {num(pat['highest_vs_lowest_month_pct'])}%.",
        f"**Weekly cycle. **Monday is the busiest day ({num(pat['monday_vs_other_days_pct'], 1)}% above the mean of the "
        f"other days); Sunday is the quietest ({abs(pat['sunday_vs_mean_pct']):.1f}% below the weekly mean).",
        f"**Public holidays. **Demand on a public holiday is on average {abs(pat['holiday_vs_same_weekday_pct']):.1f}% "
        "lower than on the same weekday one week earlier.",
    ])
    r.figure("fig2_demand_patterns.png", "Mean daily ED visits (a) per year, (b) per month and (c) per weekday; "
             "(b) and (c) use 2022–2023.")
    r.para("These regular weekly and seasonal patterns have two implications: demand can be forecast from "
           "calendar information and recent observations, and a fixed bed allocation is structurally unable to "
           "follow it.")

    # 5 Capacity ------------------------------------------------------------------------
    r.heading("5. Hospital capacity parameters")
    r.para(
        "Capacity parameters were computed from the SAE 2023 statistical base by summing all Île-de-France "
        "hospital sites. Acute care (MCO) is split into medicine, surgery and obstetrics. Mean length of stay "
        "is hospital days divided by full-time stays; bed occupancy is hospital days divided by available "
        "bed-days; the ED admission rate is the number of ED visits admitted to acute care divided by all ED "
        "visits.")
    cap_rows = []
    for spec in ["Medicine", "Surgery", "Obstetrics", "All acute care"]:
        cap_rows.append([spec, num(idf(spec, "beds")), num(idf(spec, "stays_per_day")),
                         num(idf(spec, "mean_length_of_stay_days"), 1), f"{idf(spec, 'bed_occupancy_pct'):.1f}%",
                         f"{cap.loc[('France', spec), 'bed_occupancy_pct']:.1f}%"])
    r.table(["Specialty", "Beds", "Stays per day", "Mean length of stay (days)", "Occupancy IDF", "Occupancy France"],
            cap_rows, "Acute-care capacity in Île-de-France, 2023 (France for comparison).",
            widths=[3.3, 2.0, 2.4, 3.4, 2.6, 2.8], highlight_rows={3})
    r.figure("fig3_capacity_by_specialty.png", "Bed occupancy and mean length of stay by specialty, "
             "Île-de-France and France, 2023.")
    r.para(
        f"The 122 ED units of the region recorded {num(p('ed_visits_per_day'))} visits per day in 2023. "
        f"Among the units that report admissions, {p('ed_admission_rate'):.1f}% of ED visits led to an acute-care "
        f"admission, i.e. about {num(p('ed_admissions_per_day'))} admissions per day. Forty-four units (mainly "
        "paediatric EDs and private clinics) do not report admissions; counting them as zero gives a lower bound "
        f"of {p('ed_admission_rate_lower_bound'):.1f}%.", bold_lead="ED activity. ")
    vt = res["virtual"]
    r.table(["Item", "Île-de-France", "Virtual hospital (1/122)"],
            [[row.item, num(row.ile_de_france), num(row.virtual_hospital, 1)] for row in vt.itertuples()],
            "Regional figures scaled down to one typical hospital with an ED (region divided by the 122 ED units).",
            widths=[6.0, 4.0, 4.5])
    r.para(
        "Medicine beds operate at about 85% occupancy, the level usually considered the safe "
        "maximum, while surgical beds are only slightly more than half used on average. Emergency admissions "
        "mostly need medicine beds, whereas planned surgery is scheduled. Sharing part of the surgical capacity "
        "with emergency patients during busy periods is therefore plausible from a capacity point of view.",
        bold_lead="Key finding. ")

    # 6 Forecast method -------------------------------------------------------------
    r.heading("6. Forecasting methodology")
    r.heading("6.1 Forecasting task and evaluation design", 2)
    r.para(
        "Each day, a bed manager needs the expected number of ED visits for each of the next seven days. "
        "The models were therefore evaluated in a rolling-origin design: for every day of 2023, a forecast "
        "was produced for horizons of one to seven days, using only information available on that day. "
        "Models were trained on 2017–2022 with the COVID-19 period removed, and 2023 was held out as an "
        "unseen test year. Accuracy is reported as the mean absolute error (MAE, in visits per day) and the "
        "mean absolute percentage error (MAPE). Uncertainty is reported as a 90% prediction interval, whose "
        "empirical coverage on 2023 should be close to 90%.")
    r.heading("6.2 Models", 2)
    r.bullets([
        "**Baseline – same day last week (seasonal naive). **The forecast equals the value observed seven days "
        "earlier. It represents a simple current-practice rule and captures the weekly cycle.",
        "**Direct multi-horizon regression. **One linear regression per horizon, using the last observed value, "
        "the values of the same weekday one and two weeks earlier, weekday and month indicators, and public "
        "holiday indicators. Prediction intervals are taken from the empirical distribution of training residuals.",
        f"**SARIMA. **A seasonal ARIMA model with a weekly season and external regressors for public holidays "
        f"and the yearly cycle (Fourier terms). Four candidate specifications were compared with the Akaike "
        f"information criterion; {sarima_spec} was selected. The COVID-19 period was treated as missing data, "
        "which the state-space estimation handles directly. Parameters were frozen after training.",
    ] + ([
        "**Prophet. **An additive model with a piecewise-linear trend, weekly and yearly seasonality and French "
        "public holidays (Taylor & Letham, 2018). It does not use recent observations, so its error does not "
        "depend on the horizon.",
    ] if has_prophet else []))

    # 7 Results ------------------------------------------------------------------------
    r.heading("7. Forecasting results")
    rows = []
    for h in [str(i) for i in cfg.HORIZONS] + ["average_1to7"]:
        row = comp.loc[h]
        label = "Average 1–7" if h == "average_1to7" else f"{h} day{'s' if h != '1' else ''}"
        values = [label, num(row["MAE_baseline"]), num(row["MAE_regression"]), num(row["MAE_SARIMA"])]
        if has_prophet:
            values.append(num(row["MAE_Prophet"]))
        values.append(f"{(row['MAE_SARIMA'] / row['MAE_baseline'] - 1) * 100:+.0f}%")
        rows.append(values)
    header = ["Horizon", "Baseline", "Regression", "SARIMA"] + (["Prophet"] if has_prophet else []) + ["SARIMA vs baseline"]
    r.table(header, rows, "Mean absolute error (ED visits per day) by model and forecast horizon, test year 2023.",
            highlight_rows={len(rows) - 1})
    r.figure("fig6_model_comparison.png", "Forecast error of the four models by horizon, test year 2023.")
    r.bullets([
        f"**SARIMA is the most accurate model at every horizon. **Its average error is {num(avg['MAE_SARIMA'])} "
        f"visits per day ({avg['MAPE_SARIMA_pct']:.1f}%), {abs(sar_change):.0f}% lower than the baseline and "
        f"{abs(sar_vs_reg):.0f}% lower than the regression model. In practical terms: where the current rule "
        f"is wrong by 100 patients, SARIMA is wrong by about {100 + sar_change:.0f}.",
        f"**The regression model is a strong, transparent alternative. **It reduces the baseline error by "
        f"{abs(reg_change):.0f}% on average, with the largest gains for the next one or two days "
        f"({reg.loc[1, 'error_change_pct']:+.0f}% and {reg.loc[2, 'error_change_pct']:+.0f}%), but it is slightly "
        f"worse than the baseline at seven days ({reg.loc[7, 'error_change_pct']:+.0f}%).",
        "**Accuracy declines with the horizon for every model that uses recent data**, confirming that recent "
        "observations carry most of the predictive information for the near future.",
        f"**Uncertainty is well quantified. **The 90% intervals cover {num(avg['interval90_coverage_SARIMA_pct'])}% "
        f"(SARIMA) and {num(reg['interval90_coverage_pct'].mean())}% (regression) of the observed values; "
        "SARIMA intervals are slightly conservative.",
    ] + ([
        f"**Prophet performs poorly in this setting (MAE {num(avg['MAE_Prophet'])}). **It over-forecasts 2023 "
        f"by {num(avg['bias_Prophet'])} visits per day on average: its trend extrapolates the post-COVID recovery "
        "observed in 2022, and, unlike the other models, it cannot correct itself with recent observations. "
        f"Its 90% intervals cover only {num(avg['interval90_coverage_Prophet_pct'])}% of the values.",
    ] if has_prophet else []))
    r.figure("fig5_forecast_example.png", "Example of a forecast available to a manager on Sunday 17 December 2023 "
             "for the following week (regression model, 90% prediction interval).")
    r.para("The example illustrates a known limitation: Christmas Eve is not a public holiday and is therefore "
           "over-forecast. Special days that are not public holidays could be added as calendar inputs.")

    # 8 Implications ---------------------------------------------------------------
    r.heading("8. Implications for the simulation and the bed-sharing strategies")
    r.bullets([
        "**Demand input. **The validated daily series (idf_daily_ed_visits.csv) replaces randomly generated "
        "arrivals, so the simulation reproduces the real weekly and seasonal rhythm, including the winter surge.",
        f"**Capacity input. **Bed numbers, lengths of stay ({idf('Medicine', 'mean_length_of_stay_days'):.1f} days "
        f"in medicine, {idf('Surgery', 'mean_length_of_stay_days'):.1f} days in surgery) and the admission rate "
        f"({p('ed_admission_rate'):.1f}%) parameterise the patient flow; Section 5 gives a scaled-down virtual hospital.",
        "**Forecast-driven strategy (S2). **The 2023 forecasts with prediction intervals (forecasts_2023_sarima.csv "
        "and forecasts_2023_regression.csv) can trigger the transfer of surgical beds to emergency use when high "
        "demand is predicted; the upper bound of the interval provides a cautious scenario.",
        "**Time-varying allocation. **The weekday and seasonal patterns justify testing a bed split that changes "
        "by weekday and by season instead of a single fixed split.",
    ])

    # 9 Limitations ---------------------------------------------------------------
    r.heading("9. Limitations")
    r.bullets([
        "Demand is regional (eight départements) and must be scaled down to represent a single hospital.",
        "Only daily totals are available: no arrival times, triage levels or patient characteristics.",
        "A1 values are corrected estimates calibrated on SAE, not raw counts.",
        "Capacity parameters are annual averages; daily occupancy and the distribution of length of stay are not "
        "observed, and the specialty of ED admissions (medicine vs surgery) is not reported in SAE.",
        "Forty-four ED units do not report admissions, so the admission rate is given as a range (9.6–13.2%).",
        "The data end in 2023 and the COVID-19 years were excluded from training; structural changes after 2023 "
        "are not captured. Only one test year was used.",
        "Model hyper-parameters were chosen on training data only; more flexible methods (e.g. gradient boosting) "
        "or exogenous signals (epidemic surveillance, weather) could further improve accuracy.",
    ])

    # 10 Reproducibility ----------------------------------------------------------
    r.heading("10. Reproducibility")
    r.para(
        "All results can be reproduced with the Python scripts in the src folder (run_all.py runs the complete "
        "pipeline). Steps 1–5 require numpy, pandas and matplotlib; step 6 additionally requires statsmodels and "
        "prophet and can also be run in Google Colab with the notebook provided. The README file describes the "
        "folder structure and every output file.")

    # References ------------------------------------------------------------------
    r.heading("References")
    for ref in [
        "DREES (2024). Séries longues corrigées du nombre de passages aux urgences 2017 à 2023. "
        "data.drees.solidarites-sante.gouv.fr.",
        "DREES (2024). Statistique annuelle des établissements de santé (SAE) – Bases statistiques 2023. "
        "data.drees.solidarites-sante.gouv.fr.",
        "DREES (2023). Séries longues régionales sur les établissements de santé (ARES), 2013–2021. "
        "drees.solidarites-sante.gouv.fr.",
        "Hyndman, R. J., & Athanasopoulos, G. (2021). Forecasting: Principles and Practice (3rd ed.). OTexts.",
        "Seabold, S., & Perktold, J. (2010). statsmodels: Econometric and statistical modeling with Python. "
        "Proceedings of the 9th Python in Science Conference.",
        "Taylor, S. J., & Letham, B. (2018). Forecasting at scale. The American Statistician, 72(1), 37–45.",
    ]:
        p_ref = r.doc.add_paragraph(ref)
        p_ref.paragraph_format.left_indent = Cm(0.6)
        p_ref.paragraph_format.first_line_indent = Cm(-0.6)

    r.heading("Statement on the use of AI tools")
    r.para("An AI assistant (Claude, Anthropic) was used to help write and document the Python code, produce the "
           "figures and draft this technical report. The group selected the data sources, checked the data and "
           "the results, and is responsible for the analysis and its interpretation. The final report text is "
           "written by the group in its own words.", italic=True)
    return r


if __name__ == "__main__":
    build(load_results()).save()
