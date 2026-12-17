"""Ward visual: every bed is a square, every patient a dot. Two wards side by side."""
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sim import ED, SURG, PT_ED, PT_PLAN

COLS = 32
BED_ED, BED_SURG, BED_LENT = "#FBDCC8", "#D6E6F7", "#F5D547"
DOT_ED, DOT_PLAN, DOT_WAIT = "#D9480F", "#1C64B0", "#B00020"
MAX_WAIT_DOTS = 96


def _xy(n):
    i = np.arange(n)
    return i % COLS, -(i // COLS)          # row-major, top to bottom


def _wait_xy(q):
    q = min(q, MAX_WAIT_DOTS)
    i = np.arange(q)
    return (i % COLS), 3 - (i // COLS)    # waiting area above the ward


def _traces(snaps, d):
    pool, occ, base = snaps["pool"][d], snaps["occ"][d], snaps["base_pool"]
    x, y = _xy(len(pool))
    lent = (pool == ED) & (base == SURG)
    col = np.where(lent, BED_LENT, np.where(pool == ED, BED_ED, BED_SURG))
    q = int(snaps["queue"][d])
    wx, wy = _wait_xy(q)
    e, s = occ == PT_ED, occ == PT_PLAN
    return [
        go.Scatter(x=x, y=y, mode="markers", hoverinfo="skip", showlegend=False,
                   marker=dict(symbol="square", size=14, color=col,
                               line=dict(width=0.5, color="#9AA5B1"))),
        go.Scatter(x=x[e], y=y[e], mode="markers", name="ED patient", hoverinfo="skip",
                   marker=dict(size=6, color=DOT_ED)),
        go.Scatter(x=x[s], y=y[s], mode="markers", name="Planned (surgical) patient",
                   hoverinfo="skip", marker=dict(size=6, color=DOT_PLAN)),
        go.Scatter(x=wx, y=wy, mode="markers", name="Waiting for a bed", hoverinfo="skip",
                   marker=dict(size=8, color=DOT_WAIT, symbol="triangle-up")),
    ]


def _caption(name, daily, d):
    r = daily.iloc[d]
    return (f"<b>{name}</b> · ED beds {r.ed_beds} (lent {r.beds_lent}) · "
            f"ED occ {r.ed_occupancy:.0%} · waiting {r.waiting} · "
            f"cancelled today {r.cancelled}")


def ward_figure(runs: dict, names: list, d0: int, d1: int | None = None, height=620):
    """Static (d1=None) or animated (frames d0..d1) side-by-side wards."""
    d1 = d0 if d1 is None else d1
    fig = make_subplots(rows=1, cols=len(names), horizontal_spacing=0.04,
                        subplot_titles=[_caption(n, runs[n][0], d0) for n in names])
    for c, n in enumerate(names, 1):
        for i, tr in enumerate(_traces(runs[n][1], d0)):
            tr.showlegend = (c == 1 and i > 0)
            tr.legendgroup = tr.name
            fig.add_trace(tr, row=1, col=c)
    for lab, colr in (("ED bed", BED_ED), ("Surgical bed", BED_SURG),
                      ("Surgical bed lent to ED", BED_LENT)):
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=lab,
                                 marker=dict(symbol="square", size=12, color=colr,
                                             line=dict(width=0.5, color="#9AA5B1"))),
                      row=1, col=1)
    rows = int(np.ceil(len(runs[names[0]][1]["base_pool"]) / COLS))
    for c in range(1, len(names) + 1):
        fig.update_xaxes(visible=False, range=[-1, COLS], row=1, col=c)
        fig.update_yaxes(visible=False, range=[-rows - 0.5, 4.5], row=1, col=c)
        fig.add_annotation(x=0, y=4.3, text="Waiting area (ED boarding)", showarrow=False,
                           xanchor="left", font=dict(size=11, color=DOT_WAIT),
                           row=1, col=c)
    date0 = runs[names[0]][0]["date"].iat[d0].strftime("%a %d %b %Y")
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=90, b=110),
        plot_bgcolor="white", paper_bgcolor="white",
        title=dict(text=date0, x=0.5, font=dict(size=16)),
        legend=dict(orientation="h", y=-0.16, x=0.5, xanchor="center", yanchor="top"))
    fig.update_annotations(font_size=12)

    if d1 > d0:
        base_ann = [a.to_plotly_json() for a in fig.layout.annotations]
        frames = []
        for d in range(d0, d1 + 1):
            data = []
            for n in names:
                data += _traces(runs[n][1], d)
            anns = [dict(a) for a in base_ann]
            for i, n in enumerate(names):
                anns[i]["text"] = _caption(n, runs[n][0], d)
            frames.append(go.Frame(
                data=data, name=str(d),
                layout=dict(title_text=runs[names[0]][0]["date"].iat[d].strftime("%a %d %b %Y"),
                            annotations=anns)))
        fig.frames = frames
        fig.update_layout(
            margin=dict(l=10, r=10, t=90, b=110),
            updatemenus=[dict(type="buttons", x=0, y=-0.06, xanchor="left", yanchor="top",
                              showactive=False, direction="left",
                              buttons=[
                                  dict(label="▶ Play", method="animate",
                                       args=[None, dict(frame=dict(duration=350, redraw=True),
                                                        transition=dict(duration=0),
                                                        fromcurrent=True)]),
                                  dict(label="❚❚ Pause", method="animate",
                                       args=[[None], dict(mode="immediate",
                                                          frame=dict(duration=0, redraw=False))])])],
            sliders=[dict(x=0.18, y=-0.04, len=0.82, yanchor="top", pad=dict(t=0),
                          currentvalue=dict(visible=False),
                          steps=[dict(label=runs[names[0]][0]["date"].iat[d].strftime("%d %b"),
                                      method="animate",
                                      args=[[str(d)], dict(mode="immediate",
                                                           frame=dict(duration=0, redraw=True))])
                                 for d in range(d0, d1 + 1)])])
    return fig
