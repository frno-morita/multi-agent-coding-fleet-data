"""Shared figure style for the paper: one place for fonts, colours, sizes and output.

Every figure script builds its figure through this module, so the lettering, the
palette and the export settings are identical across the manuscript:

    from create_figure import create_figure, save_figure, SERIES

    fig, ax = create_figure(width="onehalf")
    ax.bar(x, y, color=SERIES[0])
    save_figure(fig, "my_figure")

Output format
-------------
Figures are written to ``figures/`` as PNG by default (for the Markdown draft).
For the LaTeX submission, ask for vector PDF instead -- nothing else changes:

    python scripts/make_figures.py --pdf            # PDF only
    python scripts/make_figures.py --formats png,pdf

or set ``FIGURE_FORMATS=png,pdf`` in the environment. PDFs embed their fonts as
TrueType (Type 42) and carry no timestamp, so a re-run that changes nothing leaves
the file byte-identical and out of the git diff.

Sizes
-----
Figures are drawn at their printed size, so 8 pt lettering here is 8 pt on the page.
``WIDTHS_MM`` holds the Springer Nature column widths; pick one by name. Check them
against the journal's own artwork instructions before the final submission.

Colour
------
``SERIES`` holds the categorical colours, in assignment order. By default these are
matplotlib's own (the ``tab10`` cycle). Any other colour map can be chosen by name:

    python scripts/make_figures.py --cmap batlow      # Crameri's batlow, categorical order
    python scripts/make_figures.py --cmap hawaii
    python scripts/make_figures.py --cmap Dark2       # any matplotlib map works too

(or ``FIGURE_CMAP=batlow`` in the environment, or ``set_palette("batlow")`` in code).
Names are looked up first in Fabio Crameri's scientific colour maps (the ``cmcrameri``
package), then in matplotlib. For a Crameri map the categorical variant is used when
one exists -- ``batlow`` means ``batlowS`` -- whose colours are already ordered to be
as distinct as possible; a map with no categorical variant, and any continuous
matplotlib map, is sampled at both ends first and then at successive midpoints.
Append ``_r`` (``--cmap batlow_r``) to assign the same colours in reverse order, which
moves the two extreme colours -- the darkest and the near-white one -- to the last,
unused slots.

Assign slots in order, never skip or cycle, and give an entity the same slot in every
figure -- the role tables below (``MODEL_COLORS``, ``TIME_COLORS``, ...) do that for
this paper's recurring entities, and ``set_palette`` refills them. Read a colour when
you draw, not at import time, so a palette chosen on the command line takes effect.
Text is always drawn in the ink colours, never in a series colour.
"""

from __future__ import annotations

import os
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager, patheffects
from matplotlib.ticker import FuncFormatter

REPO_ROOT = Path(__file__).resolve().parent.parent
FIGURE_DIR = REPO_ROOT / "figures"

# ---------------------------------------------------------------------------- sizes

MM = 1 / 25.4  # inches per millimetre

#: Springer Nature figure widths (large-format journals: 84 / 129 / 174 mm).
WIDTHS_MM = {"single": 84, "onehalf": 129, "full": 174}
MAX_HEIGHT_MM = 234

FONT_SIZE = 8  # pt, at printed size
FONT_SIZE_SMALL = 7
#: Tried in order; the first one installed wins. Arial/Helvetica is what the
#: publisher asks for; Liberation Sans and Arimo are metric-compatible stand-ins.
FONT_FAMILIES = ["Arial", "Helvetica", "Liberation Sans", "Arimo", "DejaVu Sans"]

PNG_DPI = 300

# --------------------------------------------------------------------------- colour

SURFACE = "#ffffff"
INK = "#191919"  # primary text
INK_MUTED = "#666666"  # axis ticks and labels, legends, annotations
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
NEUTRAL = "#b4b4b4"  # "other", "not attributable": a class that is not a series

#: How many categorical slots a palette provides.
N_SERIES = 8

#: Categorical slots, in assignment order. Filled by ``set_palette``; the list object
#: itself never changes, so ``from create_figure import SERIES`` stays valid.
SERIES: list[str] = []

# Roles: the entities that recur across this paper's figures, each pinned to one slot
# so that "Kimi K3" or "waiting on the operator" is the same colour everywhere. Keys
# are the display labels used by telemetry.py. Each table lists its series in slot
# order; the labels after the bar are not series and are drawn in NEUTRAL.
MODEL_COLORS: dict[str, str] = {}
TIME_COLORS: dict[str, str] = {}
FAMILY_COLORS: dict[str, str] = {}
BUCKET_COLORS: dict[str, str] = {}
CODE_COLORS: dict[str, str] = {}
ACTIVITY_COLORS: dict[str, str] = {}
_ROLES = [
    (MODEL_COLORS, ["Claude Opus 5", "Kimi K3", "Claude Fable 5"], ["Other"]),
    (TIME_COLORS, ["Model generating", "Tools executing", "Waiting on operator question",
                   "Idle between turns / stalled"], ["Not attributable"]),
    (FAMILY_COLORS, ["Product phases 0–7", "File format (F)", "Fleet tooling (TOOL)"], ["Other"]),
    (BUCKET_COLORS, ["Coordination/Fleet", "Product"], ["Other"]),
    (CODE_COLORS, ["Rust, product code", "Rust, test code", "Web UI and shaders", "Fleet tooling",
                   "Plans, briefs and logs"], []),
    (ACTIVITY_COLORS, ["Sessions started", "Tasks completed", "Commits landed"], []),
]


def _spread(n: int) -> list[float]:
    """Positions 0, 1, 1/2, 1/4, 3/4, 1/8, ...: both ends, then successive midpoints."""
    positions, denominator = [0.0, 1.0], 2
    while len(positions) < n:
        positions += [k / denominator for k in range(1, denominator, 2)]
        denominator *= 2
    return positions[:n]


def _find_colormap(name: str):
    """``(colormap, is_categorical)`` for a Crameri or matplotlib colour-map name."""
    try:
        import cmcrameri.cm as crameri
    except ImportError:
        crameri = None
    if crameri is not None:
        if not name.endswith("S") and hasattr(crameri, name + "S"):
            return getattr(crameri, name + "S"), True  # "batlow" -> categorical batlowS
        if hasattr(crameri, name):
            return getattr(crameri, name), name.endswith("S")
    if name in mpl.colormaps:
        found = mpl.colormaps[name]
        # matplotlib's qualitative maps (tab10, Set2, Dark2, ...) are short colour lists.
        return found, isinstance(found, mpl.colors.ListedColormap) and found.N <= 20
    hint = "" if crameri is not None else " (Crameri's maps need: pip install cmcrameri)"
    raise ValueError(f"unknown colour map {name!r}{hint}")


def _categorical_colors(name: str | None, n: int) -> list[str]:
    # "<name>_r" hands the same n colours out in the opposite order (see set_palette).
    reverse = bool(name) and name.endswith("_r")
    if reverse:
        name = name[:-2]
        if not name:
            raise ValueError("unknown colour map '_r'")
    if not name:
        # matplotlib's default cycle, without its grey: grey here means "not a series".
        colors = [c for c in mpl.colormaps["tab10"].colors if len(set(c)) > 1]
    else:
        found, categorical = _find_colormap(name)
        if not categorical:
            colors = found(_spread(n))
        elif hasattr(found, "colors"):
            colors = found.colors  # a listed map: its own order is the categorical order
        else:
            # A categorical list wrapped as an interpolating map: Crameri's lists hold
            # 100 colours, and a 100-entry lookup table lands exactly on each of them.
            colors = found.resampled(100)(range(100))
    colors = [mpl.colors.to_hex(c) for c in list(colors)[:n]]
    if len(colors) < n:
        raise ValueError(f"colour map {name!r} has {len(colors)} colours; {n} are needed")
    return colors[::-1] if reverse else colors


def set_palette(name: str | None = None) -> None:
    """Choose the categorical palette by colour-map name; ``None`` is matplotlib's default.

    A trailing ``_r`` (``batlow_r``) reverses the palette: the same ``N_SERIES`` colours,
    assigned last-to-first. A palette taken from a sequential map starts with the map's
    two ends -- its darkest colour and one close to white -- so reversed, those two move
    to the last slots, which no figure here reaches, and the first slots get the
    mid-range colours. Reversing the underlying map instead would only swap the two ends.

    Refills ``SERIES`` and every role table in place, so it may be called after the
    figure scripts have been imported -- which is how ``--cmap`` works.
    """
    SERIES[:] = _categorical_colors(name, N_SERIES)
    for table, series, neutral in _ROLES:
        table.clear()
        table.update({label: SERIES[slot] for slot, label in enumerate(series)})
        table.update({label: NEUTRAL for label in neutral})


set_palette(os.environ.get("FIGURE_CMAP") or None)

LINE_WIDTH = 1.4
HAIRLINE = 0.5
#: White edge drawn around touching fills, so segments separate without an outline.
GAP = 0.8


def ink_on(fill: str) -> str:
    """Text colour that stays readable on top of a filled mark."""
    r, g, b = mpl.colors.to_rgb(fill)
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return INK if luminance > 0.55 else "#ffffff"


# ---------------------------------------------------------------------------- style


def _font_family() -> str:
    installed = {f.name for f in font_manager.fontManager.ttflist}
    return next((name for name in FONT_FAMILIES if name in installed), "sans-serif")


def apply_style() -> None:
    """Install the house style as matplotlib defaults. Idempotent."""
    mpl.rcParams.update(
        {
            "font.family": _font_family(),
            "font.size": FONT_SIZE,
            "axes.titlesize": FONT_SIZE,
            "axes.labelsize": FONT_SIZE,
            "xtick.labelsize": FONT_SIZE_SMALL,
            "ytick.labelsize": FONT_SIZE_SMALL,
            "legend.fontsize": FONT_SIZE_SMALL,
            "figure.titlesize": FONT_SIZE,
            "text.color": INK,
            "axes.labelcolor": INK_MUTED,
            "axes.titlecolor": INK,
            "xtick.color": INK_MUTED,
            "ytick.color": INK_MUTED,
            "xtick.labelcolor": INK_MUTED,
            "ytick.labelcolor": INK_MUTED,
            # Recessive frame: a baseline, hairline horizontal grid, nothing else.
            "axes.edgecolor": AXIS,
            "axes.linewidth": HAIRLINE,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "axes.axisbelow": True,
            "grid.color": GRID,
            "grid.linewidth": HAIRLINE,
            "grid.linestyle": "-",
            "xtick.major.width": HAIRLINE,
            "xtick.minor.width": HAIRLINE,
            "xtick.major.size": 2.5,
            "xtick.minor.size": 1.5,
            "ytick.major.size": 0,
            "ytick.minor.size": 0,
            "axes.prop_cycle": mpl.cycler(color=SERIES),
            "lines.linewidth": LINE_WIDTH,
            "lines.solid_capstyle": "round",
            "lines.solid_joinstyle": "round",
            "lines.markersize": 4,
            "patch.linewidth": GAP,
            "patch.edgecolor": SURFACE,
            "patch.force_edgecolor": True,
            "legend.frameon": False,
            "legend.handlelength": 1.2,
            "legend.handletextpad": 0.5,
            "legend.columnspacing": 1.4,
            "legend.borderaxespad": 0.0,
            "figure.facecolor": SURFACE,
            "axes.facecolor": SURFACE,
            "savefig.facecolor": SURFACE,
            "figure.dpi": 150,
            "savefig.dpi": PNG_DPI,
            "figure.constrained_layout.use": True,
            # Vector output: embed fonts as TrueType so text stays text.
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
        }
    )


def create_figure(width="onehalf", height=None, aspect=0.62, nrows=1, ncols=1, **subplots_kw):
    """A styled figure at printed size. Returns ``(fig, ax)`` like ``plt.subplots``.

    width   a key of ``WIDTHS_MM`` or a number of millimetres
    height  millimetres; when omitted it is ``width * aspect``
    Everything else (``sharex``, ``gridspec_kw``, ...) is passed to ``plt.subplots``.
    """
    apply_style()
    width_mm = WIDTHS_MM.get(width, width)
    height_mm = height if height is not None else width_mm * aspect
    if height_mm > MAX_HEIGHT_MM:
        raise ValueError(f"figure is {height_mm:.0f} mm tall; the page takes {MAX_HEIGHT_MM} mm")
    return plt.subplots(nrows, ncols, figsize=(width_mm * MM, height_mm * MM), **subplots_kw)


# --------------------------------------------------------------------------- output

_output = {"formats": None, "outdir": None}


def set_output(formats=None, outdir=None) -> None:
    """Choose the formats (``["png"]``, ``["pdf"]``, both) and directory for ``save_figure``."""
    if formats:
        _output["formats"] = [f.lower().lstrip(".") for f in formats]
    if outdir:
        _output["outdir"] = Path(outdir)


def output_formats() -> list[str]:
    if _output["formats"]:
        return _output["formats"]
    env = os.environ.get("FIGURE_FORMATS", "")
    return [f.strip().lower() for f in env.split(",") if f.strip()] or ["png"]


def save_figure(fig, name: str, formats=None, outdir=None, close=True) -> list[Path]:
    """Write ``<outdir>/<name>.<ext>`` for each format and return the paths."""
    outdir = Path(outdir or _output["outdir"] or FIGURE_DIR)
    outdir.mkdir(parents=True, exist_ok=True)
    # No timestamps or tool versions in the files: identical data, identical bytes.
    metadata = {"pdf": {"CreationDate": None, "ModDate": None, "Producer": None, "Creator": None},
                "png": {"Software": None}, "svg": {"Date": None}}
    paths = []
    for fmt in formats or output_formats():
        path = outdir / f"{name}.{fmt}"
        fig.savefig(path, metadata=metadata.get(fmt))
        paths.append(path)
    if close:
        plt.close(fig)
    return paths


# -------------------------------------------------------------------------- helpers


def panel_labels(axes, labels=None, dx=0.0, dy=1.04) -> None:
    """Bold lower-case panel letters -- a, b, c -- above the top-left of each panel."""
    axes = list(getattr(axes, "flat", axes))
    for ax, label in zip(axes, labels or "abcdefghijkl"):
        ax.text(dx, dy, label, transform=ax.transAxes, fontsize=FONT_SIZE + 1,
                fontweight="bold", color=INK, va="bottom", ha="left")


def legend_above(ax, ncol=None, handles=None, labels=None, x=0.0, y=1.03, **kw):
    """A frameless, left-aligned legend row above the axes."""
    if handles is None:
        handles, labels = ax.get_legend_handles_labels()
    kw.setdefault("ncol", ncol or len(handles))
    return ax.legend(handles, labels, loc="lower left", bbox_to_anchor=(x, y), **kw)


#: Surface-coloured backing, so a label is not struck through by a gridline.
_LABEL_BOX = {"facecolor": SURFACE, "edgecolor": "none", "pad": 1.0}


def headroom(ax, fraction=0.15) -> None:
    """Extend the y-axis upward so labels placed at the top clear the tallest mark."""
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi + (hi - lo) * fraction)


def figure_legend(fig, handles, labels, **kw):
    """One legend for the whole figure, in a row above all panels."""
    kw.setdefault("ncol", len(handles))
    return fig.legend(handles, labels, loc="outside upper left", **kw)


def note(ax, text, x=0.99, y=0.97, ha="right", va="top", **kw):
    """A small muted annotation in axes coordinates (sample size, median, caveat)."""
    kw.setdefault("fontsize", FONT_SIZE_SMALL)
    kw.setdefault("color", INK_MUTED)
    kw.setdefault("bbox", _LABEL_BOX)
    return ax.text(x, y, text, transform=ax.transAxes, ha=ha, va=va, **kw)


def marker_line(ax, x, label=None, y_text=0.97, side="right", **kw):
    """A thin vertical reference line (a median, a threshold) with a label beside it."""
    kw.setdefault("color", INK)
    kw.setdefault("linewidth", 0.8)
    # A surface-coloured halo keeps the line visible where it crosses a dark fill.
    kw.setdefault("path_effects", [patheffects.withStroke(linewidth=2.2, foreground=SURFACE)])
    ax.axvline(x, **kw)
    if label:
        offset = 3 if side == "right" else -3
        ax.annotate(label, xy=(x, y_text), xycoords=("data", "axes fraction"),
                    xytext=(offset, 0), textcoords="offset points",
                    ha="left" if side == "right" else "right", va="top",
                    fontsize=FONT_SIZE_SMALL, color=INK, bbox=_LABEL_BOX)


def color_boxes(boxes, colors) -> None:
    """Fill the boxes of ``ax.boxplot(..., patch_artist=True)`` and keep medians readable.

    Each median is drawn in whichever ink contrasts with its own box, so it shows on
    the darkest and the lightest slot alike.
    """
    for patch, median, color in zip(boxes["boxes"], boxes["medians"], colors):
        patch.set_facecolor(color)
        median.set_color(ink_on(color))


def end_label(ax, x, y, text, dx=4, dy=0, **kw):
    """Direct label at the end of a line or the tip of a bar."""
    kw.setdefault("fontsize", FONT_SIZE_SMALL)
    kw.setdefault("color", INK)
    kw.setdefault("va", "center")
    return ax.annotate(text, xy=(x, y), xytext=(dx, dy), textcoords="offset points", **kw)


def date_axis(ax, days, max_labels=16, fmt="%-d %b") -> None:
    """Label the plotted ``days`` along x like "5 Aug", thinning them to fit.

    Every day is labelled while there are at most ``max_labels`` of them; a longer
    window is labelled every 2nd, 3rd, ... day, always starting with the first.
    """
    import matplotlib.dates as mdates

    if os.name == "nt":  # Windows strftime spells the no-padding flag differently
        fmt = fmt.replace("%-", "%#")
    step = -(-len(days) // max_labels)  # ceiling division
    ax.set_xticks(list(days[::step]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter(fmt))


def day_label(day) -> str:
    """A date as "5 Aug" -- spelled out here because strftime's %-d is not portable."""
    return f"{day.day} {day:%b}"


def integer_axis(ax, axis="y") -> None:
    """Whole-number ticks only, for axes that count things."""
    from matplotlib.ticker import MaxNLocator

    getattr(ax, f"{axis}axis").set_major_locator(MaxNLocator(integer=True, nbins=6))


def compact(value, _pos=None) -> str:
    """1234 -> 1.2K, 5.7e9 -> 5.7B. Usable directly or as a tick formatter."""
    for limit, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(value) >= limit:
            return f"{value / limit:.3g}{suffix}"
    return f"{value:.3g}"


COMPACT = FuncFormatter(compact)
PLAIN = FuncFormatter(lambda v, _pos=None: f"{v:g}")
PERCENT = FuncFormatter(lambda v, _pos=None: f"{v:g}%")
