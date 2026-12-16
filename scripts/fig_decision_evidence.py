#!/usr/bin/env python3
"""What the decision records rest on, by subject.

Three shares per bucket -- records whose rationale cites a measurement, records that
were user-directed, records that cite an earlier record -- and, in the last panel,
how long the chain of earlier records behind each record is (a record that cites
D77, which cites D73, which cites nothing, has depth 2).

Only the two buckets are compared. The handful of records that fit neither ("Other")
are too few for a share to mean anything and are left out; they still count as links
in a chain.

The first two shares are keyword flags from scripts/decision_timeline.py; citations
and chain depth come from scripts/decision_links.py.
"""

import numpy as np

from create_figure import (BUCKET_COLORS, INK_MUTED, PERCENT, color_boxes, create_figure,
                           end_label, figure_legend, integer_axis, panel_labels)
from matplotlib.patches import Patch
from telemetry import BUCKET_NAMES, OTHER_BUCKET, chain_depth

NAME = "decision_evidence"
CAPTION = (
    "What decision records rest on, by subject: share of records that (a) cite a "
    "measurement, (b) were user-directed, (c) cite an earlier record; (d) length of the "
    "longest chain of earlier records behind each record (median, interquartile range, "
    "full range). The records that fit neither subject are not shown."
)

SHARES = {
    "cites_measurement": "Cite a measurement",
    "user_directed": "User-directed",
    "cites_earlier": "Cite an earlier record",
}


def build(data):
    records = data.decision_records.copy()
    links = data.decision_links
    depth = chain_depth(links)
    records["depth"] = records["id"].map(depth).fillna(0).astype(int)
    records["cites_earlier"] = records["id"].isin(links.loc[links["earlier"] == 1, "citing"])
    buckets = [b for b in BUCKET_COLORS
               if b != BUCKET_NAMES[OTHER_BUCKET] and (records["bucket_name"] == b).any()]
    groups = {b: records[records["bucket_name"] == b] for b in buckets}
    x = np.arange(len(buckets))
    colors = [BUCKET_COLORS[b] for b in buckets]

    fig, axes = create_figure(width="full", aspect=0.34, ncols=len(SHARES) + 1)
    for ax, (column, title) in zip(axes, SHARES.items()):
        hits = [int(groups[b][column].sum()) for b in buckets]
        sizes = [len(groups[b]) for b in buckets]
        share = [100 * h / n for h, n in zip(hits, sizes)]
        ax.bar(x, share, width=0.62, color=colors)
        for xi, value, h, n in zip(x, share, hits, sizes):
            end_label(ax, xi, value, f"{value:.0f}%\n{h}/{n}", dx=0, dy=3, ha="center",
                      va="bottom", color=INK_MUTED, linespacing=1.25)
        ax.set_ylim(0, 125)
        ax.set_yticks([0, 25, 50, 75, 100])
        ax.yaxis.set_major_formatter(PERCENT)
        ax.set_xticks([])
        ax.set_title(title, loc="left", color=INK_MUTED)

    ax = axes[-1]
    boxes = ax.boxplot([groups[b]["depth"] for b in buckets], positions=x, widths=0.55,
                       whis=(0, 100), patch_artist=True,
                       medianprops={"linewidth": 1.2},
                       whiskerprops={"color": INK_MUTED, "linewidth": 0.8},
                       capprops={"color": INK_MUTED, "linewidth": 0.8},
                       boxprops={"linewidth": 0})
    color_boxes(boxes, colors)
    ax.set_ylim(bottom=-0.4)
    integer_axis(ax)
    ax.set_xticks([])
    ax.set_xlim(-0.6, len(buckets) - 0.4)
    ax.set_title("Chain depth (records)", loc="left", color=INK_MUTED)

    figure_legend(fig, [Patch(facecolor=c) for c in colors],
                  [f"{b} (n = {len(groups[b])})" for b in buckets])
    panel_labels(axes, dx=-0.24, dy=1.03)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
