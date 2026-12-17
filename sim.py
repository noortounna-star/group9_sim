"""
Bed-sharing simulation engine (Group 9) — bed-level, one-day time step.

Virtual hospital at the scale of Hospital Clinic (lecture slide 2):
768 beds, 169,652 ED visits/year (~465/day), 53,076 admissions/year (~145/day).

Every bed belongs to a pool: ED (0) or SURGICAL/planned (1).
Strategies decide each morning how many FREE surgical beds are lent to the ED
(occupied beds never change pool):
  S0  fixed split
  S1  reactive threshold: if ED occupancy >= T, lend k free surgical beds;
      give them back when ED occupancy < T_low
  S2  proactive: same rule, but uses tomorrow's *forecast* ED occupancy

All parameters marked PLACEHOLDER are to be replaced with Ozlem's values
(A1 daily ED visits, SAE admission rate and length of stay).
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
import numpy as np
import pandas as pd

ED, SURG = 0, 1          # bed pools
FREE, PT_ED, PT_PLAN = 0, 1, 2   # who is in the bed


@dataclass
class Params:
    total_beds: int = 768
    ed_beds_base: int = 355          # fixed split (S0); rest are surgical
    ed_visits_per_day: float = 465.0  # 169,652 / 365
    admission_rate: float = 0.15     # PLACEHOLDER (SAE: dtMCO / PASSU)
    planned_weekday: float = 95.0    # PLACEHOLDER weekday pattern
    planned_weekend: float = 25.0    #   -> ~75/day; ED ~70/day; total ~145/day
    mean_los: float = 4.5            # PLACEHOLDER (SAE: JOU_MCO / SEJHC_MCO)
    winter_amplitude: float = 0.10   # PLACEHOLDER seasonality (+10% in Jan)
    threshold: float = 0.85          # T
    threshold_low: float = 0.75      # give beds back below this
    k_move: int = 15                 # beds moved per day (max)
    max_lent: int = 150              # cap on beds lent to ED
    days: int = 365
    start_date: str = "2023-01-01"
    seed: int = 1


# ---------------------------------------------------------------- inputs
def make_arrivals(p: Params, rng: np.random.Generator,
                  ed_visits: np.ndarray | None = None) -> pd.DataFrame:
    """Daily ED visits, ED admissions and planned admissions.
    If `ed_visits` (real A1 series, scaled) is given it is used instead of the
    synthetic seasonal series."""
    dates = pd.date_range(p.start_date, periods=p.days, freq="D")
    if ed_visits is None:
        doy = dates.dayofyear.values
        season = 1 + p.winter_amplitude * np.cos(2 * np.pi * (doy - 15) / 365)
        wday = np.array([1.08, 1.02, 1.00, 0.99, 1.00, 0.95, 0.96])[dates.dayofweek]
        ed_visits = rng.poisson(p.ed_visits_per_day * season * wday)
    ed_adm = rng.binomial(ed_visits.astype(int), p.admission_rate)
    planned_mean = np.where(dates.dayofweek < 5, p.planned_weekday, p.planned_weekend)
    planned = rng.poisson(planned_mean)
    return pd.DataFrame({"date": dates, "ed_visits": ed_visits,
                         "ed_adm": ed_adm, "planned": planned})


def draw_los(n: int, p: Params, rng) -> np.ndarray:
    # gamma (shape 1.5) rounded up, >= 1 day, mean ~ mean_los
    return np.maximum(1, np.ceil(rng.gamma(1.5, (p.mean_los - 0.5) / 1.5, n))).astype(int)


def seasonal_naive(series: np.ndarray, lag: int = 7) -> np.ndarray:
    """Forecast = same weekday last week (baseline in the work plan)."""
    f = np.empty_like(series, dtype=float)
    f[:lag] = series[:lag].mean()
    f[lag:] = series[:-lag]
    return f


# ---------------------------------------------------------------- engine
def simulate(p: Params, strategy: str, arrivals: pd.DataFrame,
             forecast: np.ndarray | None = None, record_beds: bool = True,
             warmup_rng_seed: int | None = None):
    """Run one year. Returns (daily DataFrame, bed snapshots dict)."""
    rng = np.random.default_rng(p.seed + 1000)   # same patients for every strategy
    N = p.total_beds
    base_pool = np.r_[np.full(p.ed_beds_base, ED), np.full(N - p.ed_beds_base, SURG)]
    pool = base_pool.copy()
    occ = np.zeros(N, dtype=np.int8)       # FREE / PT_ED / PT_PLAN
    rem = np.zeros(N, dtype=np.int32)      # days left

    # warm start: hospital ~85% full on Jan 1
    for pl, kind in ((ED, PT_ED), (SURG, PT_PLAN)):
        idx = np.flatnonzero(pool == pl)
        fill = rng.choice(idx, int(0.85 * len(idx)), replace=False)
        occ[fill] = kind
        rem[fill] = rng.integers(1, int(2 * p.mean_los) + 1, len(fill))

    if forecast is None:
        forecast = seasonal_naive(arrivals["ed_adm"].values.astype(float))

    queue = 0                    # ED patients admitted but waiting for a bed
    rows, snap_pool, snap_occ, snap_queue, snap_new = [], [], [], [], []
    surg_idx_order = np.arange(N)            # lend lowest-index surgical beds first

    for d in range(p.days):
        # 1) discharges
        rem[occ > 0] -= 1
        occ[(occ > 0) & (rem <= 0)] = FREE

        # 2) strategy: move FREE beds between pools
        ed_cap = int((pool == ED).sum())
        ed_occ = int(((pool == ED) & (occ > 0)).sum())
        if strategy == "S1":
            load = (ed_occ + queue) / ed_cap
        elif strategy == "S2":
            leaving = int(((pool == ED) & (occ > 0) & (rem == 1)).sum())
            load = (ed_occ + queue - leaving + forecast[d]) / ed_cap
        else:
            load = 0.0
        lent = int(((pool == ED) & (base_pool == SURG)).sum())
        moved = 0
        if strategy in ("S1", "S2"):
            if load >= p.threshold and lent < p.max_lent:
                cand = surg_idx_order[(pool == SURG) & (occ == FREE)]
                take = cand[: min(p.k_move, p.max_lent - lent)]
                pool[take] = ED
                moved = len(take)
            elif load < p.threshold_low and lent > 0:
                cand = np.flatnonzero((pool == ED) & (base_pool == SURG) & (occ == FREE))[::-1]
                back = cand[: p.k_move]
                pool[back] = SURG
                moved = -len(back)

        # 3) planned admissions -> surgical pool (excess cancelled)
        free_s = np.flatnonzero((pool == SURG) & (occ == FREE))
        n_plan = int(arrivals["planned"].iat[d])
        got = free_s[:n_plan]
        new_today = list(got)
        occ[got] = PT_PLAN
        rem[got] = draw_los(len(got), p, rng)
        cancelled = n_plan - len(got)

        # 4) ED admissions (+ waiting queue) -> ED pool; rest board in ED
        demand = queue + int(arrivals["ed_adm"].iat[d])
        free_e = np.flatnonzero((pool == ED) & (occ == FREE))
        got = free_e[:demand]
        new_today += list(got)
        occ[got] = PT_ED
        rem[got] = draw_los(len(got), p, rng)
        queue = demand - len(got)

        ed_cap = int((pool == ED).sum())
        ed_occ = int(((pool == ED) & (occ > 0)).sum())
        s_cap = N - ed_cap
        s_occ = int(((pool == SURG) & (occ > 0)).sum())
        rows.append(dict(
            date=arrivals["date"].iat[d], ed_beds=ed_cap, surg_beds=s_cap,
            ed_occupied=ed_occ, surg_occupied=s_occ,
            ed_occupancy=ed_occ / ed_cap, surg_occupancy=s_occ / max(s_cap, 1),
            waiting=queue, cancelled=cancelled, idle_beds=N - ed_occ - s_occ,
            beds_lent=int(((pool == ED) & (base_pool == SURG)).sum()), moved=moved,
            above_T=(ed_occ + queue) / ed_cap >= p.threshold))
        if record_beds:
            snap_pool.append(pool.copy()); snap_occ.append(occ.copy()); snap_queue.append(queue)
            snap_new.append(np.array(new_today, dtype=int))

    daily = pd.DataFrame(rows)
    snaps = dict(pool=np.array(snap_pool), occ=np.array(snap_occ),
                 queue=np.array(snap_queue), base_pool=base_pool, new=snap_new) if record_beds else None
    return daily, snaps


def summarise(daily: pd.DataFrame) -> dict:
    return {
        "ED patient-days without bed (boarding)": int(daily["waiting"].sum()),
        "Days with ED patients waiting": int((daily["waiting"] > 0).sum()),
        "Idle bed-days": int(daily["idle_beds"].sum()),
        "Cancelled planned admissions": int(daily["cancelled"].sum()),
        "Mean ED occupancy": round(daily["ed_occupancy"].mean(), 3),
        "Mean surgical occupancy": round(daily["surg_occupancy"].mean(), 3),
        "Days ED load >= T": int(daily["above_T"].sum()),
    }


def compare(p: Params, strategies=("S0", "S1", "S2"), ed_visits=None):
    rng = np.random.default_rng(p.seed)
    arr = make_arrivals(p, rng, ed_visits)
    out, runs = {}, {}
    for s in strategies:
        daily, snaps = simulate(p, s, arr)
        out[s] = summarise(daily)
        runs[s] = (daily, snaps)
    return pd.DataFrame(out), runs, arr


if __name__ == "__main__":
    table, runs, arr = compare(Params())
    print(arr[["ed_visits", "ed_adm", "planned"]].mean().round(1))
    print(table)
