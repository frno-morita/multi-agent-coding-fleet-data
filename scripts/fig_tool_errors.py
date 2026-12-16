#!/usr/bin/env python3
"""How often tool calls failed, per model and per day.

``tool_errors`` counts the calls the harness reported as failed (a non-zero exit, a
rejected edit, a missing file). Failures are rare, so the figure is expressed per
thousand calls; days with few calls are noisy and the call count is printed.
"""

import pandas as pd

from create_figure import (INK_MUTED, MODEL_COLORS, SERIES, create_figure, date_axis, end_label,
                           headroom, panel_labels)
from telemetry import MODEL_ORDER

NAME = "tool_errors"
CAPTION = (
    "Failed tool calls per thousand calls. (a) By model; (b) per day, booked to the day "
    "each session started. Errors are counted as the harness reports them."
)


def build(data):
    s = data.sessions.dropna(subset=["tool_calls", "tool_errors"])
    models = [m for m in MODEL_ORDER if (s["model_family"] == m).any()]
    by_model = s.groupby("model_family", observed=True)[["tool_calls", "tool_errors"]].sum()
    days = data.days()
    by_day = s.groupby("day")[["tool_calls", "tool_errors"]].sum().reindex(days).fillna(0)
    rate_day = 1000 * by_day["tool_errors"] / by_day["tool_calls"].where(by_day["tool_calls"] > 0)

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.34, ncols=2,
                                      gridspec_kw={"width_ratios": [4, 5]})

    for y, model in enumerate(models):
        calls, errors = by_model.loc[model, "tool_calls"], by_model.loc[model, "tool_errors"]
        rate = 1000 * errors / calls
        ax_a.barh(y, rate, height=0.62, color=MODEL_COLORS[model])
        end_label(ax_a, rate, y, f"{rate:.1f}  ({int(errors)} of {int(calls):,})", dx=4,
                  color=INK_MUTED)
    ax_a.set_yticks(range(len(models)), models)
    ax_a.set_ylim(len(models) - 0.45, -0.6)
    ax_a.set_xlim(0, 1000 * (by_model["tool_errors"] / by_model["tool_calls"]).max() * 1.7)
    ax_a.grid(axis="y", visible=False)
    ax_a.grid(axis="x", visible=True)
    ax_a.set_xlabel("Failed calls per 1,000")

    ax_b.bar(days, rate_day.fillna(0), width=0.7, color=SERIES[0])
    ax_b.set_ylabel("Failed calls per 1,000")
    headroom(ax_b, 0.05)
    date_axis(ax_b, days, max_labels=8)
    ax_b.set_xlim(days[0] - pd.Timedelta(hours=14), days[-1] + pd.Timedelta(hours=14))

    panel_labels([ax_a], dy=1.08)
    panel_labels([ax_b], labels="b", dx=-0.12, dy=1.08)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
