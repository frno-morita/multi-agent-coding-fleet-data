#!/usr/bin/env python3
"""How concentrated the waiting-on-the-operator time is, and what it does not track.

``operator_wait_s`` is the time a session's ``question`` tool call stayed open: the
agent had asked and nobody had answered. Panel (a) is the distribution itself, on a
logarithmic axis because it spans seconds to hours; panel (b) ranks sessions by their
wait and accumulates it; panel (c) sets each session's wait against the number of
messages the operator sent it, to show whether long waits were long conversations.
"""

import numpy as np

from create_figure import (PERCENT, PLAIN, SERIES, SURFACE, create_figure, end_label, headroom,
                           marker_line, note, panel_labels)

NAME = "operator_wait"
CAPTION = (
    "Agent time spent waiting on operator questions. (a) Wait per session, logarithmic "
    "axis, for sessions that waited at all; (b) cumulative share of all question-wait "
    "time held by the k sessions that waited longest; (c) each session's wait against "
    "the number of operator messages it received."
)

HIGHLIGHT = 10  # "the ten longest waits hold ..."


def build(data):
    s = data.sessions[data.sessions["timing_known"]]
    wait_h = s["operator_wait_s"] / 3600
    ranked = wait_h.sort_values(ascending=False).to_numpy()
    cumulative = 100 * np.cumsum(ranked) / ranked.sum()
    rank = np.arange(1, len(ranked) + 1)

    fig, (ax_h, ax_a, ax_b) = create_figure(width="full", aspect=0.34, ncols=3)

    waited = s.loc[s["operator_wait_s"] > 0, "operator_wait_s"] / 60
    ax_h.hist(waited, bins=np.logspace(np.log10(1 / 60), np.log10(max(600, waited.max())), 25),
              color=SERIES[0])
    ax_h.set_xscale("log")
    ax_h.set_xticks([1 / 60, 1, 60, 600], ["1 s", "1 min", "1 h", "10 h"])
    ax_h.minorticks_off()
    ax_h.set_xlabel("Time waiting on questions, per session")
    ax_h.set_ylabel("Sessions")
    headroom(ax_h, 0.2)
    median_s = s["operator_wait_s"].median()
    marker_line(ax_h, median_s / 60, f"median {median_s:.0f} s")
    note(ax_h, f"{len(s) - len(waited)} of {len(s)}\nnever waited", linespacing=1.3)

    ax_a.plot(rank, cumulative, color=SERIES[0])
    ax_a.set_xscale("log")
    ax_a.xaxis.set_major_formatter(PLAIN)
    ax_a.yaxis.set_major_formatter(PERCENT)
    ax_a.set_ylim(0, 105)
    ax_a.set_xlabel("Sessions, longest wait first")
    ax_a.set_ylabel("Cumulative share of wait time")
    k = min(HIGHLIGHT, len(ranked))
    ax_a.plot([k], [cumulative[k - 1]], "o", color=SERIES[0], markersize=5,
              markeredgecolor=SURFACE, markeredgewidth=1)
    end_label(ax_a, k, cumulative[k - 1], f"{k} sessions hold {cumulative[k - 1]:.0f}%",
              dx=6, dy=-6, va="top")
    note(ax_a, f"{ranked.sum():.0f} h in total, n = {len(ranked)}", y=0.06, va="bottom")

    ax_b.scatter(s["msgs_user"], wait_h, s=14, color=SERIES[0], edgecolor=SURFACE,
                 linewidth=0.5, alpha=0.85)
    rho = s["msgs_user"].rank().corr(wait_h.rank())
    ax_b.set_xlabel("Operator messages in the session")
    ax_b.set_ylabel("Time waiting (h)")
    ax_b.set_ylim(bottom=-0.02 * wait_h.max())
    note(ax_b, f"Spearman ρ = {rho:.2f}")

    panel_labels([ax_h, ax_a, ax_b])
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
