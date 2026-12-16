#!/usr/bin/env python3
"""Per-session effort by model, for sessions that worked on a board task.

Box plots (median, quartiles, whiskers to the 5th and 95th percentile) of four
per-session measures. The models were not run on matched tasks or in the same days,
so this describes what each was used for as much as how it behaved.
"""

from matplotlib.patches import Patch

from create_figure import (COMPACT, INK_MUTED, MODEL_COLORS, PLAIN, color_boxes, create_figure,
                           figure_legend, panel_labels)

NAME = "model_comparison"
CAPTION = (
    "Per-session effort by model, for sessions attributed to a board task: median, "
    "interquartile range, and 5th–95th percentile whiskers. Models were not assigned "
    "matched tasks. Estimated cost is the pay-as-you-go equivalent."
)

#: column -> (axis label, scale factor, logarithmic?)
METRICS = {
    "active_s": ("Active time (min)", 1 / 60, True),
    "tokens_output": ("Output tokens", 1, True),
    "tool_calls": ("Tool calls", 1, False),
    "cost_est": ("Estimated cost (USD)", 1, True),
}


def build(data):
    s = data.sessions[data.sessions["has_task"]]
    models = [m for m in MODEL_COLORS if m != "Other" and (s["model_family"] == m).any()]

    fig, axes = create_figure(width="full", aspect=0.36, ncols=len(METRICS))
    for ax, (column, (label, scale, log)) in zip(axes, METRICS.items()):
        samples = []
        for model in models:
            values = s.loc[s["model_family"] == model, column].dropna() * scale
            samples.append(values[values > 0] if log else values)
        boxes = ax.boxplot(samples, positions=range(len(models)), widths=0.55, whis=(5, 95),
                           showfliers=False, patch_artist=True,
                           medianprops={"linewidth": 1.2},
                           whiskerprops={"color": INK_MUTED, "linewidth": 0.8},
                           capprops={"color": INK_MUTED, "linewidth": 0.8},
                           boxprops={"linewidth": 0})
        color_boxes(boxes, [MODEL_COLORS[m] for m in models])
        if log:
            ax.set_yscale("log")
            ax.yaxis.set_major_formatter(COMPACT if column == "tokens_output" else PLAIN)
            ax.minorticks_off()
        else:
            ax.set_ylim(bottom=0)
        ax.set_xticks([])
        ax.set_xlim(-0.6, len(models) - 0.4)
        ax.set_title(label, loc="left", color=INK_MUTED)

    counts = s["model_family"].value_counts()
    figure_legend(fig, [Patch(facecolor=MODEL_COLORS[m]) for m in models],
                  [f"{m} (n = {counts[m]})" for m in models])
    panel_labels(axes, dx=-0.24, dy=1.03)
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
