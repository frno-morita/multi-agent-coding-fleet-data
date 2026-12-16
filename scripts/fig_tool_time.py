#!/usr/bin/env python3
"""Histograms of the time each session spent executing tools.

Tool time is ``tool_exec_s``: the union of the session's tool-call windows, minus the
windows of the ``question`` tool (those are the operator thinking, not a tool running;
see fig_operator_wait.py). Sessions whose call windows the collector could not trust
have no tool time and are left out; the panel notes say how many remain.
"""

import numpy as np

from create_figure import (PERCENT, PLAIN, SERIES, create_figure, headroom, marker_line, note,
                           panel_labels)

NAME = "tool_time"
CAPTION = (
    "Time spent executing tools, per agent session. (a) Tool-execution time on a "
    "logarithmic axis; (b) tool execution as a share of the session's active time "
    "(model generation plus tool execution). Waiting on operator questions is excluded. "
    "Vertical lines mark the medians."
)


def build(data):
    s = data.sessions[data.sessions["timing_known"]]
    minutes = s["tool_exec_s"] / 60
    share = 100 * s["tool_exec_s"] / s["active_s"]
    share = share[s["active_s"] > 0]

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.36, ncols=2)

    positive = minutes[minutes > 0]
    lo, hi = np.floor(np.log10(positive.min())), np.ceil(np.log10(positive.max()))
    bins = np.logspace(lo, hi, int((hi - lo) * 8) + 1)
    ax_a.hist(positive, bins=bins, color=SERIES[0])
    ax_a.set_xscale("log")
    ax_a.xaxis.set_major_formatter(PLAIN)
    ax_a.set_xlabel("Tool-execution time per session (min)")
    ax_a.set_ylabel("Sessions")
    headroom(ax_a)
    marker_line(ax_a, positive.median(), f"median {positive.median():.1f} min")
    note(ax_a, f"n = {len(positive)}", x=0.01, ha="left")

    ax_b.hist(share, bins=np.arange(0, 101, 5), color=SERIES[0])
    ax_b.set_xlim(0, 100)
    ax_b.xaxis.set_major_formatter(PERCENT)
    ax_b.set_xlabel("Share of active time spent in tools")
    ax_b.set_ylabel("Sessions")
    headroom(ax_b)
    marker_line(ax_b, share.median(), f"median {share.median():.0f}%")
    note(ax_b, f"n = {len(share)}", x=0.01, ha="left")

    panel_labels([ax_a, ax_b])
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
