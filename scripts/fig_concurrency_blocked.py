#!/usr/bin/env python3
"""Does a busier day mean more time blocked on the operator?

One point per calendar day, twice: the share of that day's wall-clock time spent
waiting on operator questions against (a) the number of sessions started that day and
(b) the most sessions open at the same instant that day. Both are shown because the
answer depends on which one "more agents" means. Sessions are booked to their start
day; sessions without a timing split are excluded; days with fewer than
``MIN_SESSIONS`` sessions are left out as too thin to rate.

The default corpus is the submodule's (the study window). The longer series quoted in
the text needs the extended table:  --stats stats-all.tsv
"""

from create_figure import (FONT_SIZE_SMALL, INK_MUTED, PERCENT, SURFACE, TIME_COLORS,
                           create_figure, day_label, end_label, integer_axis, panel_labels)
from telemetry import concurrency, local_day

NAME = "concurrency_blocked"
CAPTION = (
    "Fleet size against blocked time, one point per day: share of the day's agent "
    "wall-clock time spent waiting on operator questions against (a) sessions started "
    "that day and (b) the peak number of sessions open at once."
)

MIN_SESSIONS = 5


def build(data):
    s = data.sessions[data.sessions["timing_known"]]
    by_day = s.groupby("day").agg(sessions=("session", "size"), wait=("operator_wait_s", "sum"),
                                  wall=("wall_s", "sum"))
    open_now = concurrency(data.sessions)
    peak = open_now.groupby(local_day(open_now.index.to_series(), data.tz).to_numpy()).max()
    by_day["peak"] = peak.reindex(by_day.index)
    by_day["blocked"] = 100 * by_day["wait"] / by_day["wall"]
    by_day = by_day[by_day["sessions"] >= MIN_SESSIONS].dropna(subset=["peak", "blocked"])

    measures = {"sessions": "Sessions started that day",
                "peak": "Peak sessions open at once that day"}
    worst = by_day["blocked"].idxmax()

    fig, axes = create_figure(width="onehalf", aspect=0.5, ncols=2, sharey=True)
    for ax, (column, label) in zip(axes, measures.items()):
        ax.scatter(by_day[column], by_day["blocked"], s=22,
                   color=TIME_COLORS["Waiting on operator question"], edgecolor=SURFACE,
                   linewidth=0.6)
        end_label(ax, by_day.loc[worst, column], by_day.loc[worst, "blocked"], day_label(worst),
                  dx=5)
        integer_axis(ax, "x")
        ax.set_xlim(0, by_day[column].max() * 1.12)
        ax.set_xlabel(label)
        rho = by_day[column].rank().corr(by_day["blocked"].rank())
        ax.set_title(f"Spearman ρ = {rho:+.2f}, n = {len(by_day)} days", loc="right",
                     fontsize=FONT_SIZE_SMALL, color=INK_MUTED)
    axes[0].yaxis.set_major_formatter(PERCENT)
    axes[0].set_ylim(-3, max(100, by_day["blocked"].max() * 1.08))
    axes[0].set_ylabel("Wall-clock time blocked on questions")
    panel_labels(axes)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
