# Group 9 – Shared beds simulation (Noor's part)

Visual, bed-level simulation of a virtual hospital at the scale of Hospital Clínic
(768 beds, ~465 ED visits/day, ~145 admissions/day), one-day time step, year 2023.

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Files
- `sim.py`: simulation engine (bed pools, strategies S0, S1, S2, metrics). `python sim.py` prints the comparison table.
- `hospital_view.py`: hospital floor plan (Emergency Department + 24 wards of 32 beds in double rooms); patients walk to their bed each day.
- `viz.py`: first simple grid visual (kept as back-up).
- `app.py`: Streamlit app with a **Hospital view** tab and a **Results** tab.
- `hospital_simulation.html`: standalone floor-plan animation for the whole of 2023 (S0, S1, S2). Opens in any browser.

## Model (daily loop)
1. Discharges (length of stay finished).
2. The strategy moves **free** beds between pools (occupied beds never move):
   - **S0**: fixed split (default 355 ED / 413 surgical).
   - **S1**: if ED load (occupied + waiting) / ED beds ≥ T, lend up to k free surgical beds; give them back below T_low.
   - **S2**: same rule, but uses tomorrow's projected load (seasonal-naive forecast of ED admissions minus known discharges).
3. Planned admissions go to surgical beds; if there are none, the admission is cancelled.
4. ED admissions go to ED beds; if there are none, the patients wait (boarding) and are first in line the next day.

## Provisional parameters (replace with Özlem's A1 / SAE values)
| Parameter | Value now | Source to use |
|---|---|---|
| ED visits/day | 465, with +10% winter seasonality and a weekday pattern | A1 2023 (scaled) |
| Admission rate | 0.15 | SAE: dtMCO ÷ PASSU |
| Planned admissions | 95 on weekdays, 25 at weekends | assumption, checked against SAE |
| Mean length of stay | 4.5 days (gamma) | SAE: JOU_MCO ÷ SEJHC_MCO |

To use the real series, pass the daily ED visits as an array: `compare(Params(), ed_visits=my_array)`.
To use her forecast in S2, pass `forecast=` to `simulate()`.
