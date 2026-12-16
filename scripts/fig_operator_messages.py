#!/usr/bin/env python3
"""How much the operator typed: messages per session, and messages per day.

``msgs_user`` counts the human messages in a session, including the one that started
it. The operator's own attention is the scarce resource in this study, so this is the
other half of the blocked-time story: not how long sessions waited, but how often a
person had to write.
"""

import numpy as np
import pandas as pd

from create_figure import (ACTIVITY_COLORS, INK_MUTED, SERIES, SURFACE, create_figure, date_axis,
                           end_label, headroom, integer_axis, legend_above, marker_line, note,
                           panel_labels)
from telemetry import QUESTION_PLACEMENT_UTC, plot_time

NAME = "operator_messages"
CAPTION = (
    "Operator messages. (a) Sessions by the number of messages the operator wrote in "
    "them (the first message starts the session). (b) Operator messages and sessions "
    "started per day; the line marks the question-placement rule (D90)."
)

CLIP = 10  # sessions with this many messages or more share the last bar


def build(data):
    s = data.sessions.dropna(subset=["msgs_user"])
    messages = s["msgs_user"].astype(int)
    counts = messages.clip(upper=CLIP).value_counts().reindex(range(1, CLIP + 1), fill_value=0)
    days = data.days()
    per_day = pd.DataFrame({"Operator messages": s.groupby("day")["msgs_user"].sum(),
                            "Sessions started": s.groupby("day").size()}).reindex(days).fillna(0)

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.38, ncols=2,
                                      gridspec_kw={"width_ratios": [4, 5]})

    ax_a.bar(counts.index, counts.to_numpy(), width=0.7, color=SERIES[3])
    for x, value in counts.items():
        if value:
            end_label(ax_a, x, value, str(value), dx=0, dy=3, ha="center", va="bottom",
                      color=INK_MUTED)
    ax_a.set_xticks(counts.index, [str(i) if i < CLIP else f"{CLIP}+" for i in counts.index])
    ax_a.set_xlabel("Operator messages in the session")
    ax_a.set_ylabel("Sessions")
    headroom(ax_a, 0.12)
    note(ax_a, f"median {messages.median():g}; mean {messages.mean():.1f}\n"
               f"{messages.sum():,} messages in {len(messages)} sessions\n"
               f"{100 * (messages == 1).mean():.0f}% of sessions: one message only",
         linespacing=1.4)

    ax_b.bar(days, per_day["Operator messages"], width=0.7, color=SERIES[3],
             label="Operator messages")
    ax_b.plot(days, per_day["Sessions started"], color=ACTIVITY_COLORS["Sessions started"],
              marker="o", markersize=4, markeredgecolor=SURFACE, markeredgewidth=0.8,
              label="Sessions started")
    ax_b.set_ylabel("Count per day")
    ax_b.set_ylim(bottom=0)
    integer_axis(ax_b)
    date_axis(ax_b, days, max_labels=8)
    ax_b.set_xlim(days[0] - pd.Timedelta(hours=14), days[-1] + pd.Timedelta(hours=14))
    cut = pd.Timestamp(QUESTION_PLACEMENT_UTC)
    cut_x = plot_time(pd.Series([cut]), data.tz).iloc[0] - pd.Timedelta(hours=12)
    marker_line(ax_b, cut_x, "question-placement\nrule (D90)", side="left")
    legend_above(ax_b, y=1.04)

    panel_labels([ax_a], dy=1.08)
    panel_labels([ax_b], labels="b", dx=-0.12, dy=1.08)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
