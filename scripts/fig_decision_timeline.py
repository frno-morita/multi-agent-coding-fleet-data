#!/usr/bin/env python3
"""Decision records per day, by what the decision was about.

Reads ``analysis/decision-timeline.tsv``, which scripts/decision_timeline.py derives
from PLAN.md and the hand-assigned buckets in ``analysis/decision-buckets.tsv``.
Re-run that script first if either has changed.
"""

import pandas as pd

from create_figure import BUCKET_COLORS, create_figure, date_axis, integer_axis, legend_above
from decision_timeline import BUCKETS

NAME = "decision_timeline"
CAPTION = (
    "Decision records per day by subject: how the agent sessions coordinate "
    "(Coordination/Fleet) or the product they build. \"Other\" holds the records "
    "that fit neither."
)


def build(data):
    d = data.decisions.set_index("day")
    days = pd.date_range(d.index.min(), d.index.max(), freq="D")
    d = d.reindex(days, fill_value=0)

    fig, ax = create_figure(width="onehalf", aspect=0.5)
    bottom = 0
    for column, label in BUCKETS.values():
        ax.bar(days, d[column], bottom=bottom, width=0.7, color=BUCKET_COLORS[label], label=label)
        bottom = bottom + d[column]
    ax.set_ylabel("Decision records")
    date_axis(ax, days, max_labels=8)
    integer_axis(ax)
    ax.set_xlim(days[0] - pd.Timedelta(hours=14), days[-1] + pd.Timedelta(hours=14))
    legend_above(ax, y=1.04)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
