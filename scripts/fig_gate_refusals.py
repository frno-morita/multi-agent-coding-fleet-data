#!/usr/bin/env python3
"""How many times the verification gate refused a session before it landed.

``done_refusals`` counts the runs of the gate that refused a session's task (``done``
events with a red result, D77) before the run that accepted it. Conflicts at
landing are ``land`` events and are not in this count. The collector writes the field
only where it could read the session's ``done`` events from the board -- zero is a
measured zero, never a default -- so the sample is the later part of the study, not
all of it.
"""

import numpy as np

from create_figure import INK_MUTED, SERIES, create_figure, end_label, headroom, note

NAME = "gate_refusals"
CAPTION = (
    "Runs of the gate that refused a session's task before the run that accepted it, for "
    "the sessions in which gate events were recorded."
)


def build(data):
    refusals = data.sessions["done_refusals"].dropna().astype(int)
    counts = refusals.value_counts().reindex(range(refusals.max() + 1), fill_value=0)

    fig, ax = create_figure(width="single", aspect=0.72)
    ax.bar(counts.index, counts.to_numpy(), width=0.62, color=SERIES[0])
    for x, value in counts.items():
        end_label(ax, x, value, str(value), dx=0, dy=3, ha="center", va="bottom", color=INK_MUTED)
    ax.set_xticks(counts.index)
    ax.set_xlabel("Refused runs of the gate in the session")
    ax.set_ylabel("Sessions")
    headroom(ax, 0.12)
    first_try = 100 * counts[0] / counts.sum()
    note(ax, f"passed at the first run: {first_try:.0f}%\nmean refusals: {np.mean(refusals):.2f}\n"
             f"n = {counts.sum()}", linespacing=1.4)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
