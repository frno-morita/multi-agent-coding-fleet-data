#!/usr/bin/env python3
"""Peak context size per session, one row per model.

``peak_context`` is the largest prompt (in tokens) any single turn of the session
sent to the model -- how full the context window got at its fullest.
"""

import numpy as np

from create_figure import MODEL_COLORS, create_figure, headroom, marker_line, note

NAME = "context_peak"
CAPTION = (
    "Peak context size per session by model: the largest single-turn prompt, in "
    "thousands of tokens. Vertical lines mark each model's median."
)

BIN_K = 20  # histogram bin width, thousand tokens


def build(data):
    s = data.sessions.dropna(subset=["peak_context"])
    models = [m for m in MODEL_COLORS if m != "Other" and (s["model_family"] == m).any()]
    peak_k = s["peak_context"] / 1000
    bins = np.arange(0, np.ceil(peak_k.max() / BIN_K) * BIN_K + BIN_K, BIN_K)

    fig, axes = create_figure(width="onehalf", aspect=0.78, nrows=len(models), sharex=True,
                              sharey=True, squeeze=False)
    for ax, model in zip(axes.flat, models):
        values = peak_k[s["model_family"] == model]
        ax.hist(values, bins=bins, color=MODEL_COLORS[model])
        headroom(ax, 0.25)
        marker_line(ax, values.median(), f"median {values.median():.0f}K")
        note(ax, f"{model}, n = {len(values)}", x=0.995, y=0.96)
        ax.set_ylabel("Sessions")
    axes.flat[-1].set_xlabel("Peak context per session (thousand tokens)")
    axes.flat[-1].set_xlim(0, bins[-1])
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
