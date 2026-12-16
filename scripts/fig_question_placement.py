#!/usr/bin/env python3
"""Blocked time before and after the question-placement rule.

"Blocked" is the share of wall-clock time a session spent with a ``question`` call
open, over the sessions that have a timing split. The rule (decision D90: ask before
claiming a task or after landing it, never mid-claim) entered the agents' instructions
at ``telemetry.QUESTION_PLACEMENT_UTC``; sessions are "before" or "after" by their
start time.

This is an interrupted series, not an experiment, and the figure is built to show
what else moved: panel (a) gives every day, so the reader sees when the drop happens
relative to the rule; panel (b) repeats the comparison within each model, and once
more with the single worst night removed from the "before" side.
"""

import numpy as np
import pandas as pd

from create_figure import (INK, INK_MUTED, NEUTRAL, PERCENT, SURFACE, TIME_COLORS, create_figure,
                           date_axis, day_label, end_label, legend_above, marker_line, panel_labels)
from matplotlib.lines import Line2D
from telemetry import MODEL_ORDER, QUESTION_PLACEMENT_UTC, blocked_share, plot_time

NAME = "question_placement"
CAPTION = (
    "Share of agent wall-clock time blocked on operator questions. (a) Per day, by "
    "session start; the line marks the question-placement rule (D90). (b) Sessions "
    "started before and after the rule: all sessions, the same with the nine sessions "
    "parked overnight on 12 August removed, and within each model. Sessions without a "
    "timing split are excluded."
)

#: A session counts toward "the worst night" if it sat in a question for this long ...
NIGHT_MIN_WAIT_H = 5
#: ... and started on the calendar day (in the figure's time zone) with the most such sessions.


def build(data):
    wait_color = TIME_COLORS["Waiting on operator question"]
    s = data.sessions[data.sessions["timing_known"]]
    cut = pd.Timestamp(QUESTION_PLACEMENT_UTC)
    before, after = s[s["started"] < cut], s[s["started"] >= cut]

    days = data.days()
    by_day = s.groupby("day")[["operator_wait_s", "wall_s"]].sum().reindex(days)
    daily = 100 * by_day["operator_wait_s"] / by_day["wall_s"]

    long_waits = before[before["operator_wait_s"] > NIGHT_MIN_WAIT_H * 3600]
    night_day = long_waits.groupby("day").size().idxmax() if len(long_waits) else None
    night = long_waits[long_waits["day"] == night_day] if night_day is not None else long_waits

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.4, ncols=2,
                                      gridspec_kw={"width_ratios": [5, 4]})

    ax_a.bar(days, daily.fillna(0), width=0.7, color=wait_color)
    ax_a.yaxis.set_major_formatter(PERCENT)
    ax_a.set_ylabel("Wall-clock time blocked on questions")
    ax_a.set_ylim(0, max(100, daily.max() * 1.1))
    date_axis(ax_a, days, max_labels=8)
    ax_a.set_xlim(days[0] - pd.Timedelta(hours=14), days[-1] + pd.Timedelta(hours=14))
    cut_x = plot_time(pd.Series([cut]), data.tz).iloc[0] - pd.Timedelta(hours=12)  # bars are centred
    marker_line(ax_a, cut_x, "question-placement\nrule (D90)", y_text=0.97)

    rows = [("All sessions", before, after)]
    if len(night):
        rows.append((f"All, without the {len(night)} sessions\nparked on {day_label(night_day)}",
                     before.drop(night.index), after))
    for model in MODEL_ORDER:
        b, a = before[before["model_family"] == model], after[after["model_family"] == model]
        if len(b) >= 10 and len(a) >= 10:
            rows.append((model, b, a))

    y = np.arange(len(rows))
    for yi, (_, b, a) in zip(y, rows):
        xb, xa = 100 * blocked_share(b), 100 * blocked_share(a)
        ax_b.plot([xb, xa], [yi, yi], color=NEUTRAL, linewidth=1.2, zorder=1)
        ax_b.scatter([xb], [yi], s=34, color=NEUTRAL, edgecolor=SURFACE, linewidth=0.8, zorder=2)
        ax_b.scatter([xa], [yi], s=34, color=wait_color, edgecolor=SURFACE, linewidth=0.8, zorder=2)
        end_label(ax_b, xb, yi, f"{xb:.1f}%  (n = {len(b)})", dx=6, color=INK_MUTED)
        end_label(ax_b, xa, yi, f"{xa:.1f}%  (n = {len(a)})", dx=0, dy=-8, ha="left", va="top",
                  color=INK)
    ax_b.set_yticks(y, [label for label, _, _ in rows])
    ax_b.set_ylim(len(rows) - 0.45, -0.6)
    ax_b.set_xlim(-2, 100)
    ax_b.xaxis.set_major_formatter(PERCENT)
    ax_b.grid(axis="y", visible=False)
    ax_b.grid(axis="x", visible=True)
    ax_b.set_xlabel("Wall-clock time blocked on questions")
    legend_above(ax_b, handles=[Line2D([], [], marker="o", linestyle="", markersize=5, color=c)
                                for c in (NEUTRAL, wait_color)],
                 labels=["Started before the rule", "Started after"])

    panel_labels([ax_a], dy=1.08)
    panel_labels([ax_b], labels="b", dx=-0.62, dy=1.08)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
