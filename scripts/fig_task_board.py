#!/usr/bin/env python3
"""The task board: how long the briefs were, how much got done, and who did it.

Tasks come from ``.aurora/tasks.d`` (one row per task on the board at the checked-out
revision) and completions from ``.aurora/done`` (one marker per finished task, with the
agent that owned it and a ``forced`` flag for completions that bypassed the gate). Task
families are read off the id prefix, as in fig_throughput.py. A task counts as completed
when it has a marker.
"""

import numpy as np
import pandas as pd

from create_figure import (FAMILY_COLORS, INK_MUTED, NEUTRAL, PLAIN, SERIES, SURFACE, create_figure,
                           end_label, headroom, integer_axis, legend_above, marker_line, note,
                           panel_labels)
from matplotlib.patches import Patch
from telemetry import FAMILY_ORDER

NAME = "task_board"
CAPTION = (
    "The task board. (a) Length of each task brief, stacked by task family (logarithmic "
    "axis); the line marks the median. (b) Tasks by family: completed, completed with the "
    "gate forced, and not completed. (c) Agent names by the number of tasks each completed."
)


def build(data):
    tasks, done = data.tasks, data.done
    finished = set(done["task"])
    forced = set(done.loc[done["forced"], "task"])
    families = [f for f in FAMILY_ORDER if (tasks["family"] == f).any()]

    fig, (ax_a, ax_b, ax_c) = create_figure(width="full", aspect=0.36, ncols=3,
                                            gridspec_kw={"width_ratios": [4, 4, 3.4]})

    chars = tasks["brief_chars"].clip(lower=1)
    lo, hi = np.floor(np.log10(chars.min())), np.ceil(np.log10(chars.max()))
    bins = np.logspace(lo, hi, int((hi - lo) * 6) + 1)
    ax_a.hist([chars[tasks["family"] == f] for f in families], bins=bins, stacked=True,
              color=[FAMILY_COLORS[f] for f in families], label=families)
    ax_a.set_xscale("log")
    ax_a.xaxis.set_major_formatter(PLAIN)
    ax_a.set_xlabel("Task brief length (characters)")
    ax_a.set_ylabel("Tasks")
    headroom(ax_a, 0.18)
    marker_line(ax_a, chars.median(), f"median {chars.median():.0f}")
    note(ax_a, f"n = {len(tasks)}", x=0.01, ha="left")
    legend_above(ax_a, y=1.04, ncol=2, columnspacing=1.0)

    for y, family in enumerate(families):
        ids = set(tasks.loc[tasks["family"] == family, "task"])
        n_forced = len(ids & forced)
        n_done = len(ids & finished) - n_forced
        n_open = len(ids) - n_done - n_forced
        ax_b.barh(y, n_done, height=0.62, color=FAMILY_COLORS[family])
        ax_b.barh(y, n_forced, left=n_done, height=0.62, color=FAMILY_COLORS[family], hatch="////",
                  edgecolor=SURFACE)
        ax_b.barh(y, n_open, left=n_done + n_forced, height=0.62, facecolor=SURFACE, edgecolor=NEUTRAL,
                  linewidth=0.8)
        end_label(ax_b, len(ids), y, f"{len(ids)}", dx=4, color=INK_MUTED)
    ax_b.set_yticks(range(len(families)), [f.replace(" (", "\n(") for f in families])
    ax_b.set_ylim(len(families) - 0.45, -0.6)
    ax_b.set_xlim(0, tasks["family"].value_counts().max() * 1.12)
    ax_b.grid(axis="y", visible=False)
    ax_b.grid(axis="x", visible=True)
    ax_b.set_xlabel("Tasks on the board")
    legend_above(ax_b, handles=[Patch(facecolor=INK_MUTED, edgecolor=SURFACE),
                                Patch(facecolor=INK_MUTED, edgecolor=SURFACE, hatch="////"),
                                Patch(facecolor=SURFACE, edgecolor=NEUTRAL, linewidth=0.8)],
                 labels=["Completed", "Forced", "Open"], y=1.04, columnspacing=1.0)

    per_agent = done.groupby("agent").size()
    counts = per_agent.value_counts().sort_index()
    ax_c.bar(counts.index, counts.to_numpy(), width=0.7, color=SERIES[0])
    ax_c.set_xlabel("Tasks completed per agent name")
    ax_c.set_ylabel("Agent names")
    integer_axis(ax_c, "x")
    headroom(ax_c, 0.12)
    top = per_agent.sort_values(ascending=False).head(10).sum() / per_agent.sum()
    note(ax_c, f"{len(per_agent)} agent names\n{len(done)} tasks completed\n"
               f"busiest 10 names: {100 * top:.0f}%", linespacing=1.4)

    panel_labels([ax_a], dx=-0.14, dy=1.08)
    panel_labels([ax_b], labels="b", dx=-0.36, dy=1.08)
    panel_labels([ax_c], labels="c", dx=-0.2, dy=1.08)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
