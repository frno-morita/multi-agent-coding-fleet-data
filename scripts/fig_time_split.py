#!/usr/bin/env python3
"""Where the fleet's wall-clock time went, per day and over the whole study.

Every session's wall time is split into model generation, tool execution, waiting on
an operator question, and idle/stalled time; the split is exact to the second for
sessions with trusted call windows and lumped as "not attributable" for the rest.
Hours are booked to the day the session *started*, so a session left waiting
overnight shows up on the evening it began.
"""

import matplotlib.pyplot as plt
import pandas as pd

from create_figure import (FONT_SIZE_SMALL, TIME_COLORS, create_figure, date_axis, ink_on,
                           legend_above, panel_labels)
from telemetry import TIME_CLASSES

NAME = "time_split"
CAPTION = (
    "Agent wall-clock time by activity. (a) Agent-hours per day, booked to the day each "
    "session started; (b) share of all recorded agent-hours. \"Not attributable\" covers "
    "sessions whose tool-call windows were too short for the collector to trust."
)


def build(data):
    s = data.sessions
    hours = s.groupby("day")[list(TIME_CLASSES)].sum().reindex(data.days(), fill_value=0) / 3600
    total = hours.sum()

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.5, nrows=2,
                                      gridspec_kw={"height_ratios": [6, 1]})

    bottom = 0
    for column, label in TIME_CLASSES.items():
        ax_a.bar(hours.index, hours[column], bottom=bottom, width=0.7,
                 color=TIME_COLORS[label], label=label)
        bottom = bottom + hours[column]
    ax_a.set_ylabel("Agent-hours")
    date_axis(ax_a, hours.index)
    ax_a.set_xlim(hours.index[0] - pd.Timedelta(hours=14), hours.index[-1] + pd.Timedelta(hours=14))
    legend_above(ax_a, y=1.04)

    # One whole, split into parts: each segment carries its share when it fits.
    left = 0
    for column, label in TIME_CLASSES.items():
        width = 100 * total[column] / total.sum()
        ax_b.barh(0, width, left=left, height=0.8, color=TIME_COLORS[label])
        text = f"{width:.0f}%  ({total[column]:.0f} h)" if width >= 12 else f"{width:.0f}%"
        if width >= 4:
            ax_b.text(left + 0.8, 0, text, va="center", ha="left",
                      fontsize=FONT_SIZE_SMALL, color=ink_on(TIME_COLORS[label]))
        left += width
    ax_b.set_xlim(0, 100)
    ax_b.set_ylim(-0.5, 0.5)
    ax_b.axis("off")
    ax_b.set_title(f"Share of {total.sum():.0f} recorded agent-hours", loc="left",
                   fontsize=FONT_SIZE_SMALL, color=plt.rcParams["axes.labelcolor"], pad=3)

    panel_labels([ax_a, ax_b], dx=-0.06, dy=1.02)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
