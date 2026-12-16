#!/usr/bin/env python3
"""How long sessions lasted, and how much of the agent time the longest ones hold.

Wall time is the interval from a session's first to its last event, including time spent
waiting for the operator. The median session is short; a few very long ones (mostly
sessions left open on a question) carry a large part of the total.
"""

import numpy as np

from create_figure import (INK_MUTED, MODEL_COLORS, PERCENT, PLAIN, SERIES, create_figure, GRID,
                           HAIRLINE, headroom, legend_above, marker_line, note, panel_labels)
from telemetry import MODEL_ORDER

NAME = "session_duration"
CAPTION = (
    "Session wall time. (a) Distribution on a logarithmic axis, stacked by model; the "
    "line marks the median. (b) Share of all agent-hours held by the longest sessions: "
    "sessions ranked from longest to shortest."
)


def build(data):
    s = data.sessions.dropna(subset=["wall_s"])
    s = s[s["wall_s"] > 0]
    minutes = s["wall_s"] / 60
    models = [m for m in MODEL_ORDER if (s["model_family"] == m).any()]

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.38, ncols=2)

    lo, hi = np.floor(np.log10(minutes.min())), np.ceil(np.log10(minutes.max()))
    bins = np.logspace(lo, hi, int((hi - lo) * 8) + 1)
    ax_a.hist([minutes[s["model_family"] == m] for m in models], bins=bins, stacked=True,
              color=[MODEL_COLORS[m] for m in models], label=models)
    ax_a.set_xscale("log")
    ax_a.xaxis.set_major_formatter(PLAIN)
    ax_a.set_xlabel("Session wall time (min)")
    ax_a.set_ylabel("Sessions")
    headroom(ax_a, 0.18)
    marker_line(ax_a, minutes.median(), f"median {minutes.median():.0f} min")
    note(ax_a, f"n = {len(minutes)}", x=0.01, ha="left")
    legend_above(ax_a, y=1.04)

    ranked = np.sort(s["wall_s"].to_numpy())[::-1]
    held = 100 * np.cumsum(ranked) / ranked.sum()
    rank = 100 * np.arange(1, len(ranked) + 1) / len(ranked)
    ax_b.plot(np.r_[0, rank], np.r_[0, held], color=SERIES[0])
    ax_b.plot([0, 100], [0, 100], color=GRID, linewidth=HAIRLINE * 2, zorder=0)
    ax_b.set_xlim(0, 100)
    ax_b.set_ylim(0, 100)
    ax_b.xaxis.set_major_formatter(PERCENT)
    ax_b.yaxis.set_major_formatter(PERCENT)
    ax_b.grid(axis="x", visible=True)
    ax_b.set_xlabel("Longest sessions, as a share of all sessions")
    ax_b.set_ylabel("Share of all agent-hours")
    for share in (10, 25):
        value = held[int(np.ceil(share / 100 * len(held))) - 1]
        ax_b.plot([share, share], [0, value], color=INK_MUTED, linewidth=0.6, linestyle=":")
        ax_b.annotate(f"longest {share}%: {value:.0f}% of hours", xy=(share, value),
                      xytext=(6, -3), textcoords="offset points", va="top", fontsize=7,
                      color=INK_MUTED)
    note(ax_b, f"{ranked.sum() / 3600:.0f} agent-hours in total", x=0.99, y=0.05, va="bottom")

    panel_labels([ax_a], dx=-0.1, dy=1.08)
    panel_labels([ax_b], labels="b", dx=-0.18, dy=1.08)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
