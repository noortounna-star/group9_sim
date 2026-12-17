"""Group 9 — Shared beds between ED and planned admissions. Run:  streamlit run app.py"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sim import Params, compare
from viz import ward_figure

st.set_page_config(page_title="Group 9 · Shared beds simulation", layout="wide")
st.title("Shared beds: ED vs planned admissions")
st.caption("Virtual hospital at the scale of Hospital Clínic (768 beds, ~465 ED visits/day). "
           "Year simulated: 2023. Parameters marked as provisional will be replaced by the "
           "values from A1 / SAE.")

with st.sidebar:
    st.header("Strategy settings")
    T = st.slider("Threshold T (ED load that triggers lending)", 0.70, 0.98, 0.85, 0.01)
    T_low = st.slider("Give beds back below", 0.50, float(T) - 0.01, min(0.75, T - 0.05), 0.01)
    k = st.slider("k: beds moved per day", 1, 50, 15)
    max_lent = st.slider("Max beds lent to ED", 10, 300, 150, 10)
    ed_base = st.slider("Fixed split: ED beds (S0)", 250, 450, 355, 5)
    st.header("Scenario")
    winter = st.slider("Winter peak (+% ED visits in January)", 0, 30, 10) / 100
    seed = st.number_input("Random seed", 1, 999, 1)


@st.cache_data(show_spinner="Simulating 365 days…")
def run(T, T_low, k, max_lent, ed_base, winter, seed):
    p = Params(threshold=T, threshold_low=T_low, k_move=k, max_lent=max_lent,
               ed_beds_base=ed_base, winter_amplitude=winter, seed=int(seed))
    return compare(p)


table, runs, arrivals = run(T, T_low, k, max_lent, ed_base, winter, seed)
dates = runs["S0"][0]["date"]

tab_ward, tab_results = st.tabs(["🛏️ Ward view", "📊 Results S0 vs S1 vs S2"])

with tab_ward:
    c1, c2, c3 = st.columns([1, 1, 2])
    other = c1.radio("Compare S0 with", ["S1", "S2"], horizontal=True,
                     help="S1 reactive threshold · S2 proactive (uses 7-day forecast)")
    mode = c2.radio("View", ["Animate a period", "Single day"], horizontal=True)
    if mode == "Single day":
        day = c3.select_slider("Day", options=list(range(len(dates))), value=20,
                               format_func=lambda i: dates.iat[i].strftime("%a %d %b"))
        fig = ward_figure(runs, ["S0", other], day)
    else:
        start = c3.date_input("Start", dates.iat[0].date(), min_value=dates.iat[0].date(),
                              max_value=dates.iat[-60].date())
        d0 = int((pd.Timestamp(start) - dates.iat[0]).days)
        n = st.slider("Days to animate", 7, 60, 30)
        fig = ward_figure(runs, ["S0", other], d0, d0 + n - 1)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Each square is a bed and each dot a patient. Yellow squares are surgical beds "
               "lent to the ED by the strategy; red triangles are admitted ED patients waiting "
               "for a bed (boarding).")

with tab_results:
    st.subheader("Year 2023 — key metrics")
    st.dataframe(table, use_container_width=True)
    a, b = st.columns(2)
    colors = {"S0": "#6B7280", "S1": "#D9480F", "S2": "#1C64B0"}
    f1, f2 = go.Figure(), go.Figure()
    for s, (daily, _) in runs.items():
        f1.add_scatter(x=daily.date, y=daily.waiting, name=s, line=dict(color=colors[s], width=1.6))
        f2.add_scatter(x=daily.date, y=daily.ed_beds, name=s, line=dict(color=colors[s], width=1.6))
    f1.update_layout(title="ED patients waiting for a bed", height=360, yaxis_title="patients")
    f2.update_layout(title="Beds assigned to the ED pool", height=360, yaxis_title="beds")
    a.plotly_chart(f1, use_container_width=True)
    b.plotly_chart(f2, use_container_width=True)
    st.download_button("Download daily results (CSV)",
                       pd.concat({s: d for s, (d, _) in runs.items()}, names=["strategy"]).to_csv(),
                       "daily_results.csv")
