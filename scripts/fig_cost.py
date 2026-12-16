#!/usr/bin/env python3
"""What the fleet would have cost at pay-as-you-go prices, per day and per model.

``cost_est`` is the collector's estimate of the session's own token use at list prices
(cache reads priced as cache reads); ``sub_cost_est`` is the same for subagents a session
started. Nothing here was billed this way for every model, so read it as a common unit of
effort, not an invoice.
"""

import pandas as pd

from create_figure import (INK_MUTED, MODEL_COLORS, COMPACT, create_figure, date_axis, end_label,
                           legend_above, panel_labels)
from telemetry import MODEL_ORDER

NAME = "cost"
CAPTION = (
    "Estimated pay-as-you-go cost. (a) Cost per day by model, booked to the day each "
    "session started (subagents excluded). (b) Total estimated cost per model: the "
    "session's own use (solid) and its subagents (light)."
)


def build(data):
    s = data.sessions
    models = [m for m in MODEL_ORDER if (s["model_family"] == m).any()]
    days = data.days()
    per_day = (s.groupby(["day", "model_family"], observed=False)["cost_est"].sum()
               .unstack("model_family").reindex(days).fillna(0))
    totals = s.groupby("model_family", observed=True)[["cost_est", "sub_cost_est"]].sum()

    fig, (ax_a, ax_b) = create_figure(width="full", aspect=0.38, ncols=2,
                                      gridspec_kw={"width_ratios": [5, 4]})

    bottom = 0
    for model in models:
        ax_a.bar(days, per_day[model], bottom=bottom, width=0.7, color=MODEL_COLORS[model],
                 label=model)
        bottom = bottom + per_day[model]
    ax_a.set_ylabel("Estimated cost per day (USD)")
    ax_a.yaxis.set_major_formatter(COMPACT)
    date_axis(ax_a, days, max_labels=8)
    ax_a.set_xlim(days[0] - pd.Timedelta(hours=14), days[-1] + pd.Timedelta(hours=14))
    legend_above(ax_a, y=1.04)

    grand = totals.to_numpy().sum()
    for y, model in enumerate(models):
        own, sub = totals.loc[model, "cost_est"], totals.loc[model, "sub_cost_est"]
        ax_b.barh(y, own, height=0.62, color=MODEL_COLORS[model])
        ax_b.barh(y, sub, left=own, height=0.62, color=MODEL_COLORS[model], alpha=0.45)
        end_label(ax_b, own + sub, y, f"${own + sub:,.0f}  ({100 * (own + sub) / grand:.0f}%)",
                  dx=4, color=INK_MUTED)
    ax_b.set_yticks(range(len(models)), models)
    ax_b.set_ylim(len(models) - 0.45, -0.6)
    ax_b.set_xlim(0, totals.sum(axis=1).max() * 1.35)
    ax_b.xaxis.set_major_formatter(COMPACT)
    ax_b.grid(axis="y", visible=False)
    ax_b.grid(axis="x", visible=True)
    ax_b.set_xlabel("Estimated cost over the study (USD)")

    panel_labels([ax_a], dx=-0.1, dy=1.08)
    panel_labels([ax_b], labels="b", dx=-0.3, dy=1.08)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
