#!/usr/bin/env python3
"""Which decision records build on which: every citation, as an arc.

Records sit on one axis in the order they were recorded, coloured by subject. An arc
joins a record to each earlier record its text cites. Arcs drawn above the axis
start from coordination records; arcs below start from product records and, in grey,
from the few records that fit neither bucket. Arc colour is the subject of the
*citing* record, so a coordination arc landing on a product-coloured dot is a
coordination decision leaning on a product one.
"""

import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Arc

from create_figure import (BUCKET_COLORS, GRID, INK_MUTED, SURFACE, create_figure, day_label,
                           legend_above, note)
from telemetry import BUCKET_NAMES, COORDINATION_BUCKET, PRODUCT_BUCKET

NAME = "decision_chains"
CAPTION = (
    "Citations between decision records. Records are ordered as recorded and coloured "
    "by subject; each arc joins a record to an earlier record it cites. Arcs above the "
    "axis start from coordination records, arcs below from product records; records "
    "that fit neither subject, and the arcs from them, are grey. The shaded band spans "
    "the records of the two busiest coordination days."
)


def build(data):
    records = data.decision_records
    links = data.decision_links
    links = links[(links["earlier"] == 1) & links["citing"].isin(records["id"])
                  & links["cited"].isin(records["id"])]
    # Position = rank in recording order, so gaps in the numbering leave no holes.
    position = dict(zip(records["id"], range(1, len(records) + 1)))
    first = COORDINATION_BUCKET

    fig, ax = create_figure(width="full", aspect=0.5)
    for row in links.itertuples():
        a, b = position[row.cited], position[row.citing]
        above = row.citing_bucket == first
        span = b - a
        ax.add_patch(Arc(((a + b) / 2, 0), span, span, theta1=0 if above else 180,
                         theta2=180 if above else 360, linewidth=0.6, alpha=0.55,
                         color=BUCKET_COLORS[BUCKET_NAMES[row.citing_bucket]]))

    # The two consecutive days with the most coordination records, as a band of records.
    per_day = records[records["bucket"] == first].groupby("day").size().asfreq("D", fill_value=0)
    burst_end = per_day.rolling(2).sum().idxmax()
    in_burst = records[(records["day"] <= burst_end)
                       & (records["day"] >= burst_end - np.timedelta64(1, "D"))]
    lo, hi = position[in_burst["id"].iloc[0]] - 0.5, position[in_burst["id"].iloc[-1]] + 0.5
    ax.axvspan(lo, hi, color=GRID, linewidth=0, zorder=0)
    ax.annotate(f"{in_burst['day'].iloc[0].day}–{day_label(in_burst['day'].iloc[-1])}",
                xy=((lo + hi) / 2, 0.98), xycoords=("data", "axes fraction"), ha="center",
                va="top", fontsize=7, color=INK_MUTED)

    for label, color in BUCKET_COLORS.items():
        rows = records[records["bucket_name"] == label]
        ax.scatter([position[i] for i in rows["id"]], np.zeros(len(rows)), s=16, color=color,
                   edgecolor=SURFACE, linewidth=0.5, zorder=3, label=label)

    above = links[links["citing_bucket"] == first]
    below = links[links["citing_bucket"] != first]
    span_of = lambda rows: (rows["citing"].map(position) - rows["cited"].map(position))  # noqa: E731
    top = span_of(above).max() / 2 if len(above) else 1
    bottom = span_of(below).max() / 2 if len(below) else 1
    ax.set_xlim(0, len(records) + 1)
    ax.set_ylim(-bottom * 1.08, top * 1.25)
    ax.set_aspect("auto")
    ax.set_yticks([])
    ax.grid(visible=False)
    ax.spines["bottom"].set_visible(False)
    ticks = [1] + list(range(10, len(records) - 4, 10)) + [len(records)]
    ax.set_xticks(ticks, [records["id"].iloc[i - 1] for i in ticks])
    ax.tick_params(axis="x", length=0, pad=2)
    ax.set_xlabel("Decision record, in order of recording")
    legend_above(ax, handles=[Line2D([], [], marker="o", linestyle="", markersize=4, color=c)
                              for c in BUCKET_COLORS.values()], labels=list(BUCKET_COLORS))
    product = below[below["citing_bucket"] == PRODUCT_BUCKET]
    note(ax, f"from coordination records: {len(above)} citations", x=0.005, y=0.90, ha="left")
    note(ax, f"from product records: {len(product)} citations", x=0.005, y=0.04,
         ha="left", va="bottom")
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
