#!/usr/bin/env python3
"""Every session of the study on one time axis, and how many were open at once.

The upper panel draws each session as a horizontal stroke from its first to its last
message, stacked in start order; long strokes are sessions left open (typically
waiting on the operator overnight). The lower panel counts the sessions open at each
instant. "Open" is not "busy": a session blocked on a question still counts.
"""

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

from create_figure import (MODEL_COLORS, SERIES, create_figure, date_axis, end_label, legend_above,
                           panel_labels)
from telemetry import concurrency, plot_time

NAME = "fleet_timeline"
CAPTION = (
    "The fleet over the study period. (a) One stroke per agent session from first to "
    "last message, in start order, coloured by model; (b) number of sessions open at "
    "the same instant. Long strokes are sessions left waiting on the operator."
)


def build(data):
    s = data.sessions.reset_index(drop=True)
    start, end = plot_time(s["started"], data.tz), plot_time(s["ended"], data.tz)

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.62, nrows=2, sharex=True,
                                      gridspec_kw={"height_ratios": [3, 2]})

    present = [m for m in MODEL_COLORS if (s["model_family"] == m).any()]
    for model in present:
        rows = s.index[s["model_family"] == model]
        ax_a.hlines(rows, start[rows], end[rows], color=MODEL_COLORS[model], linewidth=0.6,
                    capstyle="butt")
    ax_a.set_ylim(len(s), -1)  # first session at the top
    ax_a.set_ylabel("Session (start order)")
    ax_a.grid(axis="x", visible=True)
    ax_a.grid(axis="y", visible=False)
    legend_above(ax_a, y=1.03, handles=[Line2D([], [], color=MODEL_COLORS[m], linewidth=2)
                                        for m in present], labels=present)

    open_now = concurrency(s)
    t = plot_time(open_now.index.to_series(), data.tz)
    ax_b.fill_between(t, open_now.to_numpy(), step="post", color=SERIES[0], alpha=0.12, linewidth=0)
    ax_b.step(t, open_now.to_numpy(), where="post", color=SERIES[0], linewidth=0.8)
    peak = open_now.idxmax()
    peak_t = plot_time(pd.Series([peak]), data.tz).iloc[0]
    ax_b.plot([peak_t], [open_now.max()], "o", color=SERIES[0], markersize=4,
              markeredgecolor=plt.rcParams["axes.facecolor"], markeredgewidth=0.8)
    end_label(ax_b, peak_t, open_now.max(), f"peak {int(open_now.max())}", dx=5)
    ax_b.set_ylim(0, open_now.max() * 1.15)
    ax_b.set_ylabel("Sessions open")
    ax_b.grid(axis="x", visible=True)
    first, last = start.min().normalize(), end.max().normalize() + pd.Timedelta(days=1)
    date_axis(ax_b, pd.date_range(first, last, freq="D"))
    ax_b.set_xlim(first, last)

    panel_labels([ax_a, ax_b], dx=-0.07, dy=1.0)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
