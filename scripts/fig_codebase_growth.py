#!/usr/bin/env python3
"""What the fleet built, in lines and tests, day by day.

Reads analysis/repo-growth.tsv (scripts/repo_growth.py): the size of the repository at
each day's last commit, by category, and the number of Rust ``#[test]`` functions.
A day without commits repeats the previous day's size. The split of Rust into product
and test code is by convention (trailing ``#[cfg(test)]`` modules), not by parsing.
The tests were written by the agents; their count is a size, not a quality measure.
"""

import pandas as pd

from create_figure import (CODE_COLORS, COMPACT, SERIES, SURFACE, create_figure, date_axis,
                           end_label, legend_above, panel_labels)
from telemetry import CODE_CLASSES

NAME = "codebase_growth"
CAPTION = (
    "Size of the study repository at the end of each day. (a) Lines by category; Rust "
    "test code is everything from a file's first #[cfg(test)] line on, plus tests/ "
    "directories. (b) Number of Rust #[test] functions, all agent-written."
)


def build(data):
    growth = data.repo_growth
    days = pd.date_range(growth["day"].min(), growth["day"].max(), freq="D")
    lines = (growth.pivot(index="day", columns="category", values="lines")
             .reindex(days).ffill()[list(CODE_CLASSES)])
    tests = growth.groupby("day")["rust_tests"].first().reindex(days).ffill()

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.62, nrows=2, sharex=True,
                                      gridspec_kw={"height_ratios": [5, 2]})

    bottom = 0
    for key, label in CODE_CLASSES.items():
        ax_a.bar(days, lines[key], bottom=bottom, width=0.7, color=CODE_COLORS[label], label=label)
        bottom = bottom + lines[key]
    ax_a.yaxis.set_major_formatter(COMPACT)
    ax_a.set_ylabel("Lines in the repository")
    legend_above(ax_a, y=1.04)

    ax_b.plot(days, tests, color=SERIES[0], marker="o", markersize=4, markeredgecolor=SURFACE,
              markeredgewidth=0.8)
    end_label(ax_b, days[-1], tests.iloc[-1], f"{int(tests.iloc[-1]):,}", dx=5)
    ax_b.set_ylim(0, tests.max() * 1.15)
    ax_b.yaxis.set_major_formatter(COMPACT)
    ax_b.set_ylabel("#[test] functions")
    date_axis(ax_b, days)
    ax_b.set_xlim(days[0] - pd.Timedelta(hours=14), days[-1] + pd.Timedelta(hours=26))

    panel_labels([ax_a, ax_b], dx=-0.07, dy=1.02)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
