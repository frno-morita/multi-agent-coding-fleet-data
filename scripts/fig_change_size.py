#!/usr/bin/env python3
"""Output tokens against the size of the change a session produced.

``diff_ins + diff_del`` is the session's diff against the integration branch, in
lines; it is recorded only where the collector could resolve the session's commits,
so early sessions are absent. Both axes are logarithmic.
"""

from create_figure import COMPACT, MODEL_COLORS, PLAIN, SURFACE, create_figure, legend_above, note

NAME = "change_size"
CAPTION = (
    "Output tokens against lines changed (insertions plus deletions) per session, on "
    "logarithmic axes, for the sessions with a recorded diff."
)


def build(data):
    s = data.sessions.dropna(subset=["diff_lines"])
    s = s[(s["diff_lines"] > 0) & (s["tokens_output"] > 0)]

    fig, ax = create_figure(width="onehalf", aspect=0.62)
    for model, color in MODEL_COLORS.items():
        rows = s[s["model_family"] == model]
        if len(rows):
            ax.scatter(rows["diff_lines"], rows["tokens_output"], s=14, color=color,
                       edgecolor=SURFACE, linewidth=0.5, alpha=0.9, label=model)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(PLAIN)
    ax.yaxis.set_major_formatter(COMPACT)
    ax.minorticks_off()
    ax.grid(axis="x", visible=True)
    ax.set_xlabel("Lines changed in the session (insertions + deletions)")
    ax.set_ylabel("Output tokens")
    legend_above(ax)
    rho = s["diff_lines"].rank().corr(s["tokens_output"].rank())
    note(ax, f"Spearman ρ = {rho:.2f}, n = {len(s)}", y=0.04, va="bottom")
    return fig


if __name__ == "__main__":
    from make_figures import main

    main(default=[NAME])
