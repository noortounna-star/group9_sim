"""Step 4 - Hospital capacity parameters for the simulation (SAE 2023).

Source
    DREES, SAE 2023 statistical base (annual hospital survey, one row per hospital site).
    Tables: ID (identity, département), MCO (acute-care beds, stays, days),
    URGENCES2 (ED visits and ED visits admitted to hospital, one row per ED unit).

Definitions (MCO = acute care: medicine, surgery, obstetrics)
    Beds                 LIT_x   beds in full hospitalisation on 31 December
    Available bed-days   JLI_x   bed-days that could be used during the year
    Hospital days        JOU_x   days actually spent in hospital
    Stays                SEJHC_x full-hospitalisation stays (at least one night)
    Mean length of stay  = JOU_x / SEJHC_x
    Bed occupancy        = JOU_x / JLI_x
    ED admission rate    = dtMCO / PASSU (ED visits admitted to acute care / ED visits)

    44 of the 122 Île-de-France ED units (mainly paediatric units and private clinics)
    leave dtMCO empty. The main admission rate therefore uses only the units that report it;
    counting the others as zero gives a lower bound.

Outputs
    data/processed/idf_capacity_parameters_2023.csv   parameters for the simulation
    results/table_capacity_by_specialty.csv
    results/table_virtual_hospital.csv                region scaled to one typical hospital
    figures/fig3_capacity_by_specialty.png
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config as cfg

SPECIALTIES = {"MED": "Medicine", "CHI": "Surgery", "OBS": "Obstetrics", "MCO": "All acute care"}


def capacity_by_specialty(mco: pd.DataFrame) -> pd.DataFrame:
    """Beds, length of stay and occupancy per specialty."""
    rows = []
    for code, label in SPECIALTIES.items():
        beds, bed_days = mco[f"LIT_{code}"].sum(), mco[f"JLI_{code}"].sum()
        days, stays = mco[f"JOU_{code}"].sum(), mco[f"SEJHC_{code}"].sum()
        rows.append({"specialty": label, "beds": beds, "stays_per_year": stays,
                     "stays_per_day": stays / 365, "mean_length_of_stay_days": days / stays,
                     "bed_occupancy_pct": days / bed_days * 100})
    return pd.DataFrame(rows).set_index("specialty")


def ed_activity(ed: pd.DataFrame) -> dict[str, float]:
    """ED visits, admissions and admission rate (main value and lower bound)."""
    visits = ed["PASSU"].sum()
    reporting = ed[ed["DTMCO"].fillna(0) > 0]
    return {
        "ed_units": len(ed),
        "ed_units_reporting_admissions": len(reporting),
        "ed_visits_per_year": visits,
        "ed_visits_per_day": visits / 365,
        "ed_admission_rate_pct": reporting["DTMCO"].sum() / reporting["PASSU"].sum() * 100,
        "ed_admission_rate_lower_bound_pct": ed["DTMCO"].sum() / visits * 100,
    }


def figure_capacity(idf: pd.DataFrame, fra: pd.DataFrame) -> None:
    specialties = ["Medicine", "Surgery", "Obstetrics"]
    x = np.arange(len(specialties))
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.6))

    for offset, table, color, label in ((-0.2, idf, cfg.COLORS["primary"], "Île-de-France"),
                                        (0.2, fra, cfg.COLORS["neutral"], "France")):
        occ = table.loc[specialties, "bed_occupancy_pct"]
        los = table.loc[specialties, "mean_length_of_stay_days"]
        bars = ax[0].bar(x + offset, occ, width=0.38, color=color, label=label)
        ax[0].bar_label(bars, fmt="%.0f%%", fontsize=8, padding=2)
        bars = ax[1].bar(x + offset, los, width=0.38, color=color, label=label)
        ax[1].bar_label(bars, fmt="%.1f", fontsize=8, padding=2)

    ax[0].axhline(85, color=cfg.COLORS["alert"], lw=0.9, ls="--")
    ax[0].text(1.0, 87, "85% occupancy threshold", ha="center", fontsize=8, color=cfg.COLORS["alert"])
    ax[0].set(ylim=(0, 110), ylabel="Bed occupancy (%)", title="(a) Bed occupancy")
    ax[1].set(ylim=(0, 8), ylabel="Days", title="(b) Mean length of stay")
    for axis in ax:
        axis.set_xticks(x, specialties)
    fig.legend(*ax[0].get_legend_handles_labels(), loc="upper right", ncol=2, fontsize=8.5, bbox_to_anchor=(1, 0.99))
    fig.suptitle("Medicine beds are almost full, surgery beds are only about half used (2023)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    cfg.save_figure(fig, "fig3_capacity_by_specialty.png", source=cfg.SOURCE_SAE)


def main() -> None:
    cfg.apply_style()
    mco_all, ed_all = cfg.read_sae_table("MCO"), cfg.read_sae_table("URGENCES2")
    in_idf = lambda t: t[t["DEP"].isin(cfg.IDF_DEPARTEMENTS)]

    idf, fra = capacity_by_specialty(in_idf(mco_all)), capacity_by_specialty(mco_all)
    ed_idf, ed_fra = ed_activity(in_idf(ed_all)), ed_activity(ed_all)

    table = pd.concat({"Île-de-France": idf, "France": fra}, names=["area"]).round(2)
    table.to_csv(cfg.RESULTS / "table_capacity_by_specialty.csv")

    # Parameters for the simulation, in a long format that is easy to read in any language.
    params = [
        ("beds_medicine", idf.loc["Medicine", "beds"], fra.loc["Medicine", "beds"], "beds", "LIT_MED"),
        ("beds_surgery", idf.loc["Surgery", "beds"], fra.loc["Surgery", "beds"], "beds", "LIT_CHI"),
        ("beds_obstetrics", idf.loc["Obstetrics", "beds"], fra.loc["Obstetrics", "beds"], "beds", "LIT_OBS"),
        ("beds_acute_total", idf.loc["All acute care", "beds"], fra.loc["All acute care", "beds"], "beds", "LIT_MCO"),
        ("length_of_stay_medicine", idf.loc["Medicine", "mean_length_of_stay_days"],
         fra.loc["Medicine", "mean_length_of_stay_days"], "days", "JOU_MED / SEJHC_MED"),
        ("length_of_stay_surgery", idf.loc["Surgery", "mean_length_of_stay_days"],
         fra.loc["Surgery", "mean_length_of_stay_days"], "days", "JOU_CHI / SEJHC_CHI"),
        ("occupancy_medicine", idf.loc["Medicine", "bed_occupancy_pct"],
         fra.loc["Medicine", "bed_occupancy_pct"], "%", "JOU_MED / JLI_MED"),
        ("occupancy_surgery", idf.loc["Surgery", "bed_occupancy_pct"],
         fra.loc["Surgery", "bed_occupancy_pct"], "%", "JOU_CHI / JLI_CHI"),
        ("surgical_stays_per_day", idf.loc["Surgery", "stays_per_day"],
         fra.loc["Surgery", "stays_per_day"], "stays/day", "SEJHC_CHI / 365"),
        ("ed_units", ed_idf["ed_units"], ed_fra["ed_units"], "units", "rows of URGENCES2"),
        ("ed_visits_per_day", ed_idf["ed_visits_per_day"], ed_fra["ed_visits_per_day"], "visits/day", "PASSU / 365"),
        ("ed_admission_rate", ed_idf["ed_admission_rate_pct"], ed_fra["ed_admission_rate_pct"], "%",
         "dtMCO / PASSU, reporting units only"),
        ("ed_admission_rate_lower_bound", ed_idf["ed_admission_rate_lower_bound_pct"],
         ed_fra["ed_admission_rate_lower_bound_pct"], "%", "dtMCO / PASSU, all units"),
        ("ed_admissions_per_day", ed_idf["ed_visits_per_day"] * ed_idf["ed_admission_rate_pct"] / 100,
         ed_fra["ed_visits_per_day"] * ed_fra["ed_admission_rate_pct"] / 100, "patients/day",
         "ed_visits_per_day x ed_admission_rate"),
    ]
    params = pd.DataFrame(params, columns=["parameter", "ile_de_france_2023", "france_2023", "unit", "sae_formula"])
    params[["ile_de_france_2023", "france_2023"]] = params[["ile_de_france_2023", "france_2023"]].round(2)
    params.to_csv(cfg.CAPACITY_FILE, index=False)

    # Scale the region down to one typical hospital with an ED (region / number of ED units).
    n_units = ed_idf["ed_units"]
    virtual = pd.DataFrame({
        "item": ["ED visits per day", "ED admissions per day", "Medicine beds", "Surgery beds",
                 "Planned surgical stays per day"],
        "ile_de_france": [ed_idf["ed_visits_per_day"],
                          ed_idf["ed_visits_per_day"] * ed_idf["ed_admission_rate_pct"] / 100,
                          idf.loc["Medicine", "beds"], idf.loc["Surgery", "beds"], idf.loc["Surgery", "stays_per_day"]],
    })
    virtual["virtual_hospital"] = virtual["ile_de_france"] / n_units
    virtual = virtual.round(1)
    virtual.to_csv(cfg.RESULTS / "table_virtual_hospital.csv", index=False)

    figure_capacity(idf, fra)
    print(table.to_string(), "\n")
    print(params.to_string(index=False), "\n")
    print(f"Virtual hospital = Île-de-France / {n_units} ED units")
    print(virtual.to_string(index=False))


if __name__ == "__main__":
    main()
