#!/usr/bin/env python3
"""Which tools the agents called, as a share of each model's tool calls.

The collector records only each session's five most-used tools (``tool_top``), so
calls to anything outside a session's top five are known in number but not by name;
they are shown as "(not itemised)" rather than silently dropped.
"""

import numpy as np

from create_figure import (FONT_SIZE_SMALL, INK_MUTED, MODEL_COLORS, NEUTRAL, PERCENT,
                           create_figure, end_label)
from telemetry import MODEL_ORDER, tool_calls

NAME = "tool_mix"
CAPTION = (
    "Tool calls by tool, as a share of each model's calls. Only each session's five "
    "most-used tools are recorded by name; the remainder is shown as \"not itemised\"."
)

TOP = 8  # tools shown by name; the rest are folded into "other tools"
REST, UNKNOWN = "other tools", "(not itemised)"


def build(data):
    calls = tool_calls(data.sessions)
    ranking = calls[calls["tool"] != UNKNOWN].groupby("tool")["calls"].sum()
    named = list(ranking.sort_values(ascending=False).index[:TOP])
    calls["tool"] = calls["tool"].where(calls["tool"].isin(named + [UNKNOWN]), REST)
    order = named + [REST, UNKNOWN]

    models = [m for m in MODEL_ORDER if m != "Other" and (calls["model_family"] == m).any()]
    table = calls.pivot_table(index="tool", columns="model_family", values="calls",
                              aggfunc="sum", observed=True).reindex(order).fillna(0)
    share = 100 * table / table.sum()

    fig, axes = create_figure(width="full", aspect=0.36, ncols=len(models), sharey=True,
                              sharex=True, squeeze=False)
    y = np.arange(len(order))
    for ax, model in zip(axes.flat, models):
        colors = [NEUTRAL if tool in (REST, UNKNOWN) else MODEL_COLORS[model] for tool in order]
        ax.barh(y, share[model], height=0.62, color=colors)
        for yi, value in zip(y, share[model]):
            end_label(ax, value, yi, f"{value:.1f}%" if value < 10 else f"{value:.0f}%",
                      dx=3, color=INK_MUTED)
        ax.set_title(f"{model}  (n = {int(table[model].sum()):,} calls)", loc="left",
                     fontsize=FONT_SIZE_SMALL)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", visible=True)
        ax.xaxis.set_major_formatter(PERCENT)
        ax.set_xlabel("Share of tool calls")
    axes.flat[0].set_yticks(y, order)
    axes.flat[0].invert_yaxis()
    axes.flat[0].set_xlim(0, share[models].max().max() * 1.2)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
