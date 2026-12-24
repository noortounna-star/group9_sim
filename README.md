# Group 9 – Sharing hospital beds between emergency and planned admissions

Teamwork report, BSNB – Master in Biomedical Engineering, Universitat de Barcelona (December 2026).

**Authors:** Özlem Yılmaz (data, capacity parameters and demand forecasting) and Noor Tounna Mouna (simulation, strategies and interactive tool).

We study whether lending free surgery beds to medical patients reduces waiting for a bed without cancelling planned surgery, using open data from Île-de-France.

## Contents

- `hospital_simulation.html`: interactive simulation of the virtual hospital for the whole of 2023. Download it and open it in any browser; nothing needs to be installed.
- `ozlem_data_forecasting/`: data preparation, capacity parameters and forecasting models (Python). See the README in that folder.

## Virtual hospital

One average Île-de-France hospital: the regional totals divided by the 122 emergency units.

| Parameter | Value | Source |
|---|---|---|
| Medicine beds | 165 (6 wards) | SAE 2023 |
| Surgery beds | 69 (3 wards) | SAE 2023 |
| ED visits | about 93 per day, real daily series | DREES 2023 |
| ED admission rate | 13.2 % | SAE 2023 |
| Direct medical admissions | about 9 per day | Simulation input |
| Planned surgery | about 9.5 per day, mostly on weekdays | SAE 2023 |
| Mean length of stay | 6.3 days (medicine), 3.9 days (surgery) | SAE 2023 |

## Strategies

- **S0, fixed split:** no beds are shared.
- **S1, reactive:** free surgery beds are lent when medicine occupancy reaches 95 %, and returned below 90 %. At most four beds change per day.
- **S2, forecast-based:** the same rule, applied one day earlier with the SARIMA forecast of ED visits.

## Results (one simulated year)

| Scenario | Strategy | Waiting patient-days | Days with waiting | Cancelled operations |
|---|---|---|---|---|
| Real 2023 | S0 | 75 | 13 | 0 |
| Real 2023 | S1 | 18 | 3 | 0 |
| Real 2023 | S2 | 10 | 2 | 0 |
| Busy year (+20 % ED demand) | S0 | 2,020 | 120 | 0 |
| Busy year (+20 % ED demand) | S1 | 58 | 15 | 40 |
| Busy year (+20 % ED demand) | S2 | 35 | 10 | 37 |

## Data

Open data from DREES, French Ministry of Health: corrected daily ED visits 2017–2023, SAE 2023 and ARES 2013–2021.

Teaching project. Not intended for clinical use.
