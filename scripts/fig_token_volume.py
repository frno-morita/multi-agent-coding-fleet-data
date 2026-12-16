#!/usr/bin/env python3
"""Token volume by class and model, on a logarithmic axis.

Four classes are billed differently and differ by orders of magnitude: tokens read
back from the prompt cache, tokens written to it, uncached ("fresh") input, and
output. Totals are summed over every turn of every session, so a cached prefix is
counted once for each turn that re-reads it.
"""

import numpy as np

from create_figure import (COMPACT, GRID, HAIRLINE, MODEL_COLORS, SURFACE, create_figure,
                           legend_above)

NAME = "token_volume"
CAPTION = (
    "Total tokens by class and model over the study (logarithmic axis). Cache-read "
    "tokens are summed over turns: a cached prefix counts once per turn that re-reads it."
)

CLASSES = {
    "cache_read": "Cache read",
    "cache_write": "Cache write",
    "tokens_input": "Uncached input",
    "tokens_output": "Output",
}


def build(data):
    s = data.sessions
    totals = s.groupby("model_family", observed=True)[list(CLASSES)].sum()
    models = [m for m in MODEL_COLORS if m != "Other" and m in totals.index]

    fig, ax = create_figure(width="onehalf", aspect=0.42)
    y = np.arange(len(CLASSES))
    # One thin lane per model inside each class row, so equal totals do not hide each other.
    lanes = np.linspace(-0.22, 0.22, len(models)) if len(models) > 1 else [0.0]
    for model, lane in zip(models, lanes):
        values = totals.loc[model, list(CLASSES)].to_numpy(dtype=float)
        shown = values > 0  # a class a provider never reports cannot sit on a log axis
        ax.scatter(values[shown], y[shown] + lane, s=30, color=MODEL_COLORS[model],
                   edgecolor=SURFACE, linewidth=0.8, label=model, zorder=2)
    for boundary in y[:-1] + 0.5:
        ax.axhline(boundary, color=GRID, linewidth=HAIRLINE, zorder=0)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(COMPACT)
    ax.set_yticks(y, list(CLASSES.values()))
    ax.set_ylim(len(CLASSES) - 0.5, -0.5)
    ax.grid(axis="x", visible=True)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Tokens, all sessions")
    legend_above(ax)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
