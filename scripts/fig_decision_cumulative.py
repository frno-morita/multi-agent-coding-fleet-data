#!/usr/bin/env python3
"""Cumulative decision records by subject, against how busy the fleet was.

The upper panel accumulates the records of analysis/decisions.tsv per bucket; the
shaded band marks the two days on which most coordination decisions were recorded
(found from the data, not fixed), and the note counts the coordination records before,
inside and after it. The lower panel shows sessions started per day, to read the
coordination curve's plateau against a fleet that kept running.
"""

import pandas as pd

from create_figure import (BUCKET_COLORS, GRID, NEUTRAL, create_figure, date_axis, end_label,
                           integer_axis, legend_above, note, panel_labels)

NAME = "decision_cumulative"
CAPTION = (
    "Decision records over the study. (a) Cumulative records by subject; the shaded "
    "band marks the two consecutive days with the most coordination decisions, and "
    "\"Other\" holds the records that fit neither subject. (b) Agent sessions started "
    "per day."
)


def build(data):
    records = data.decision_records
    sessions = data.sessions.groupby("day").size()
    days = pd.date_range(min(records["day"].min(), sessions.index.min()),
                         max(records["day"].max(), sessions.index.max()), freq="D")
    per_day = (records.groupby(["day", "bucket_name"], observed=False).size()
               .unstack("bucket_name").reindex(days, fill_value=0))
    cumulative = per_day.cumsum()

    # The two consecutive days carrying the most coordination records.
    coordination = per_day.iloc[:, 0]
    pair = coordination.rolling(2).sum()
    burst_end = pair.idxmax()
    burst_start = burst_end - pd.Timedelta(days=1)
    half = pd.Timedelta(hours=12)

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.6, nrows=2, sharex=True,
                                      gridspec_kw={"height_ratios": [5, 2]})
    for ax in (ax_a, ax_b):
        ax.axvspan(burst_start - half, burst_end + half, color=GRID, linewidth=0, zorder=0)

    # Step at each day's end: a day's records count once that day is over.
    edges = days + half
    for label in cumulative:
        ax_a.step(edges, cumulative[label], where="post", color=BUCKET_COLORS[label], label=label)
        end_label(ax_a, edges[-1], cumulative[label].iloc[-1], str(int(cumulative[label].iloc[-1])))
    ax_a.set_ylim(bottom=0)
    ax_a.set_ylabel("Decision records (cumulative)")
    legend_above(ax_a, y=1.04)
    in_burst = int(pair.max())
    before = int(coordination[coordination.index < burst_start].sum())
    after = int(coordination[coordination.index > burst_end].sum())
    # Two lines, so the note fits to the right of the band and clear of the lowest curve.
    note(ax_a, f"Coordination records: {before} in the {len(days[days < burst_start])} days "
               f"before the shaded two,\n{in_burst} in those two, {after} in the "
               f"{len(days[days > burst_end])} days after",
         y=0.11, va="bottom", linespacing=1.3)

    ax_b.bar(days, sessions.reindex(days, fill_value=0), width=0.7, color=NEUTRAL, linewidth=0)
    ax_b.set_ylabel("Sessions started")
    integer_axis(ax_b)
    date_axis(ax_b, days)
    ax_b.set_xlim(days[0] - pd.Timedelta(hours=14), days[-1] + pd.Timedelta(hours=22))

    panel_labels([ax_a, ax_b], dx=-0.06, dy=1.02)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
