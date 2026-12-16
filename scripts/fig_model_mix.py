#!/usr/bin/env python3
"""Which model ran the sessions, day by day and either side of the question-placement rule.

The models were not assigned at random and not held constant: the fleet's mix changed
over the study, and it changed around the time the question-placement rule (D90) entered
the agents' instructions. Any before/after comparison (see fig_question_placement.py) is
therefore partly a comparison between models; this figure shows how much. Every session
is counted, whether or not it has a timing split.
"""

import pandas as pd

from create_figure import (INK_MUTED, MODEL_COLORS, PERCENT, create_figure, date_axis, end_label,
                           integer_axis, legend_above, marker_line, panel_labels)
from telemetry import MODEL_ORDER, QUESTION_PLACEMENT_UTC, plot_time

NAME = "model_mix"
CAPTION = (
    "Which model ran the sessions. (a) Sessions started per day by model; the line marks "
    "the question-placement rule (D90). (b) Share of sessions by model, for sessions "
    "started before and after the rule. The model mix changed at about the same time as "
    "the rule, so a before/after difference mixes the two."
)


def build(data):
    s = data.sessions
    cut = pd.Timestamp(QUESTION_PLACEMENT_UTC)
    days = data.days()
    models = [m for m in MODEL_ORDER if (s["model_family"] == m).any()]
    per_day = (s.groupby(["day", "model_family"], observed=False).size().unstack("model_family")
               .reindex(days).fillna(0))

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.4, ncols=2,
                                      gridspec_kw={"width_ratios": [5, 4]})

    bottom = 0
    for model in models:
        ax_a.bar(days, per_day[model], bottom=bottom, width=0.7, color=MODEL_COLORS[model],
                 label=model)
        bottom = bottom + per_day[model]
    ax_a.set_ylabel("Sessions started")
    integer_axis(ax_a)
    date_axis(ax_a, days, max_labels=8)
    ax_a.set_xlim(days[0] - pd.Timedelta(hours=14), days[-1] + pd.Timedelta(hours=14))
    cut_x = plot_time(pd.Series([cut]), data.tz).iloc[0] - pd.Timedelta(hours=12)  # bars are centred
    marker_line(ax_a, cut_x, "question-placement\nrule (D90)", side="left")
    legend_above(ax_a, y=1.04)

    groups = [("Started before\nthe rule", s[s["started"] < cut]),
              ("Started after\nthe rule", s[s["started"] >= cut])]
    for y, (_, rows) in enumerate(groups):
        share = 100 * rows["model_family"].value_counts(normalize=True)
        left = 0
        for model in models:
            width = share.get(model, 0)
            ax_b.barh(y, width, left=left, height=0.62, color=MODEL_COLORS[model])
            if width >= 6:
                ax_b.text(left + width / 2, y, f"{width:.0f}%", ha="center", va="center",
                          fontsize=7, color="#ffffff" if model != "Other" else "#191919")
            left += width
        end_label(ax_b, 100, y, f"n = {len(rows)}", dx=4, color=INK_MUTED)
    ax_b.set_yticks(range(len(groups)), [label for label, _ in groups])
    ax_b.set_ylim(len(groups) - 0.45, -0.6)
    ax_b.set_xlim(0, 100)
    ax_b.xaxis.set_major_formatter(PERCENT)
    ax_b.grid(axis="y", visible=False)
    ax_b.grid(axis="x", visible=True)
    ax_b.set_xlabel("Share of sessions started")

    panel_labels([ax_a], dx=-0.1, dy=1.08)
    panel_labels([ax_b], labels="b", dx=-0.3, dy=1.08)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
