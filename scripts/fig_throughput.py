#!/usr/bin/env python3
"""Daily activity and throughput: sessions, completed tasks, landed commits.

Completions come from the ``.aurora/done/<id>`` markers (their ``finished`` stamp),
commits from the submodule's git history, sessions from the telemetry rows. Task
families are read off the id prefix: ``0.4g`` product phases, ``F3`` file format,
``TOOL-165`` fleet tooling, everything else (GATE, PERF, SETUP) "Other".
"""

import pandas as pd

from create_figure import (ACTIVITY_COLORS, FAMILY_COLORS, SURFACE, create_figure, date_axis,
                           legend_above, panel_labels)

NAME = "throughput"
CAPTION = (
    "Daily activity over the study. (a) Sessions started, tasks completed and commits "
    "landed per day; (b) completed tasks per day by task family."
)


def build(data):
    days = data.days()
    counts = pd.DataFrame({
        "Sessions started": data.sessions.groupby("day").size(),
        "Tasks completed": data.done.groupby("day").size(),
        "Commits landed": data.commits.groupby("day").size(),
    }).reindex(days).fillna(0)
    by_family = (data.done.groupby(["day", "family"], observed=False).size()
                 .unstack("family").reindex(days).fillna(0))

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.62, nrows=2, sharex=True)

    for label in counts:
        ax_a.plot(days, counts[label], color=ACTIVITY_COLORS[label], label=label, marker="o",
                  markersize=4, markeredgecolor=SURFACE, markeredgewidth=0.8)
    ax_a.set_ylim(bottom=0)
    ax_a.set_ylabel("Count per day")
    legend_above(ax_a, y=1.04)

    bottom = 0
    for family in by_family:
        if by_family[family].sum() == 0:
            continue
        ax_b.bar(days, by_family[family], bottom=bottom, width=0.7,
                 color=FAMILY_COLORS[family], label=family)
        bottom = bottom + by_family[family]
    ax_b.set_ylabel("Tasks completed")
    legend_above(ax_b, y=1.04)
    date_axis(ax_b, days)
    ax_b.set_xlim(days[0] - pd.Timedelta(hours=14), days[-1] + pd.Timedelta(hours=14))

    panel_labels([ax_a, ax_b], dx=-0.06, dy=1.03)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
