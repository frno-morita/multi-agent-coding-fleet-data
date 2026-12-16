# scripts/

Python scripts that turn the telemetry in the `code/northern-lights` submodule into the
paper's figures and headline numbers.

```
pip install -r scripts/requirements.txt
git submodule update --init

python scripts/build_corpus.py                # the 611 sessions -> analysis/corpus.tsv
python scripts/make_figures.py                # all figures -> figures/*.png
python scripts/make_figures.py --pdf          # vector PDF, for the LaTeX submission
python scripts/make_figures.py --formats png,pdf
python scripts/make_figures.py tool_time time_split    # just these two
python scripts/fig_tool_time.py               # a figure script also runs on its own
python scripts/telemetry_summary.py           # numbers -> analysis/telemetry-summary.tsv
```

The decision figures and `codebase_growth` read tables that are derived from the submodule's
git history rather than from its telemetry. Rebuild them when the submodule or the bucket
assignment changes, then re-run `make_figures.py` and `telemetry_summary.py`:

```
python scripts/decision_timeline.py           # analysis/decisions.tsv, decision-timeline.tsv
python scripts/decision_links.py              # analysis/decision-links.tsv
python scripts/repo_growth.py                 # analysis/repo-growth.tsv
```

A full `make_figures.py` run also writes `figures/index.md`: every figure as a Markdown
image with a draft caption.

## Layout

| File | Role |
|---|---|
| `create_figure.py` | The shared style: fonts, palette, column widths, PNG/PDF export. Every figure is built with `create_figure()` and written with `save_figure()`. |
| `build_corpus.py` | Builds the session corpus: the 582 rows at the study-end commit, plus 29 recovered sessions and 31 time splits from `analysis/missing-sessions`. |
| `telemetry.py` | Loaders. Sessions (`analysis/corpus.tsv`), completion markers (`.aurora/done`), task rows (`.aurora/tasks.d`), the git history, and `analysis/decision-timeline.tsv`, each as a typed DataFrame. |
| `make_figures.py` | Runner. Finds every `fig_*.py`, builds it, saves it. |
| `fig_*.py` | One figure each: `NAME`, `CAPTION`, `build(data)`. |
| `telemetry_summary.py` | Recomputes the numbers the manuscript quotes. |
| `draft_recheck.py` | Recomputes the further numbers that the paper quotes and `telemetry_summary.py` does not carry (phases, the night of 12 Aug, idle time, the fusion comparisons, fleet size), from `analysis/corpus.tsv`, into `analysis/draft-recheck.tsv`. Rows marked "(= TS)" repeat `telemetry-summary.tsv` as a cross-check. |
| `decision_timeline.py` | Builds the decision tables in `analysis/` from PLAN.md. |
| `decision_links.py` | Which decision record cites which, from PLAN.md. |
| `repo_growth.py` | Repository size per day and category, and the Rust test count, from git. |

## Figures

| Name | Shows |
|---|---|
| `tool_time` | Histograms of tool-execution time per session, and of its share of active time |
| `time_split` | Agent-hours per day by activity, and the overall split |
| `tool_mix` | Share of tool calls by tool, per model |
| `fleet_timeline` | Every session on one time axis, and sessions open at once |
| `operator_wait` | Distribution and concentration of time spent waiting on operator questions |
| `context_peak` | Peak context size per session, per model |
| `token_volume` | Token totals by class (cache read/write, input, output) and model |
| `throughput` | Sessions, completed tasks and commits per day; completions by task family |
| `model_comparison` | Per-session active time, output tokens, tool calls and cost, by model |
| `gate_refusals` | Refused landing attempts per session |
| `change_size` | Output tokens against lines changed |
| `decision_timeline` | Decision records per day by subject |
| `decision_cumulative` | Cumulative decision records by subject, against sessions per day |
| `decision_evidence` | Share of records citing a measurement / user-directed / citing an earlier record, and citation-chain depth, by subject |
| `decision_chains` | Every citation between decision records, as an arc diagram |
| `question_placement` | Blocked time per day, and before/after the question-placement rule (overall, without the worst night, within each model) |
| `concurrency_blocked` | Blocked share per day against sessions started and against peak concurrency |
| `codebase_growth` | Lines in the repository by category and Rust `#[test]` count, per day |
| `model_mix` | Sessions started per day by model, and the model mix before and after the question-placement rule |
| `session_duration` | Distribution of session wall time by model, and the share of agent-hours held by the longest sessions |
| `operator_messages` | Operator messages per session, and operator messages against sessions started per day |
| `cost` | Estimated pay-as-you-go cost per day by model, and per model including subagents |
| `task_board` | Task brief length, tasks by family and completion status, and tasks completed per agent name |
| `tool_errors` | Failed tool calls per thousand calls, by model and per day |

## Colours

Without options the series colours are matplotlib's standard ones. `--cmap NAME` (or
`--cm NAME`, or `FIGURE_CMAP=NAME` in the environment) takes them from a named colour map:

```
python scripts/make_figures.py --cmap batlow    # Crameri: batlow, hawaii, lajolla, tokyo, ...
python scripts/make_figures.py --cmap Dark2     # or any matplotlib colour map
```

Crameri's maps come from the `cmcrameri` package (`pip install cmcrameri`). Where a map has
a categorical variant (`batlowS`, `hawaiiS`, ...) that one is used, so `--cmap batlow` is
enough; a map without one is sampled at well-separated positions instead. The choice only
changes the colours: which entity gets which slot is fixed in `create_figure.py`.

Append `_r` to reverse the palette (`--cmap batlow_r`): the same eight colours, assigned
last-to-first. A palette built from a sequential map opens with the map's two ends, its
darkest colour and one close to white; reversed, those two move to the last slots, which no
figure uses, and the series get the mid-range colours.

## Options

All scripts that read telemetry take the same data options:

- `--stats PATH` — session rows from somewhere else: another `stats.d` directory, or a
  wide TSV such as `stats-all.tsv` (which runs past the study window; combine with `--until`).
- `--since / --until YYYY-MM-DD` — restrict to a window of days.
- `--tz Europe/Stockholm` — calendar days in local time instead of UTC.
- `--repo PATH`, `--rev REV` — a different checkout or revision of the study repository.

## Adding a figure

Copy any `fig_*.py`, change `NAME`, `CAPTION` and `build()`. Take colours from the role
tables in `create_figure.py` (`MODEL_COLORS`, `TIME_COLORS`, ...) so an entity keeps its
colour across figures; add a new role there rather than picking a colour in the script.
Sizes are printed sizes — `width="single" | "onehalf" | "full"` are 84 / 129 / 174 mm —
so do not rescale figures in LaTeX; change the width in the script instead.

## Decision buckets

Every decision record is assigned by hand, in `analysis/decision-buckets.tsv`, to one of

| Code | Label | The record ... |
|---|---|---|
| `CF` | Coordination/Fleet | changes how agent sessions divide up work, claim it, hand it over, have it checked before it lands, land it, identify themselves, report to the operator, or get launched, routed and measured. This covers the shared files they work through (the board, the queues, the session and decision logs). |
| `P` | Product | changes the CAD application: its behaviour, data model, file formats, architecture, the tests of its own code, its dependencies, or its roadmap. |
| `O` | Other | governs repository practice that would bind a lone developer in the same way and changes neither the product nor the fleet's protocol, or decides both equally. |

Tie-break: would this record exist if one agent did all the work in one long session? If
not, it is `CF`. If it would and it is about the application, it is `P`.

The bucket file is a plain TSV with one header row (`id`, `bucket`, `coder`,
`decision_abbrev`) and no comment lines, so it opens in pandas or a table viewer as it is.
It was assigned by a single coder. A second coder should copy the file, re-assign
independently, and the two be compared; edit the `bucket` column only. The reason for each
assignment, and the earlier three-way coding it replaces, are in
`analysis/decision-buckets.md`. The codes, their table columns and their labels are spelled
out once, in `BUCKETS` in `decision_timeline.py`; colours are in `BUCKET_COLORS` in
`create_figure.py`. "Other" is a residue, not a third subject: the figures draw it in the
neutral grey, `decision_evidence` leaves it out, and `telemetry_summary.py` lists its records
by id.

The loaders refuse a decision table that still carries codes from another scheme, so after
editing the bucket file run `decision_timeline.py` and `decision_links.py` before anything else.

## Blocked time and the question-placement rule

"Blocked" is `operator_wait_s / wall_s` over sessions that have a timing split. Sessions
are "before" or "after" the rule by their start time against
`telemetry.QUESTION_PLACEMENT_UTC`, the commit time of TOOL-168 (`76e59e85`), which put
decision D90's rule into the agents' instructions. Change that one constant to move the cut.

## Reading the timing columns

`tool_s` in the raw rows includes the time `question` calls waited for the operator. The
loaders split it: `tool_exec_s` (tools running) and `operator_wait_s` (blocked on a
question), so that wall time = generating + tools + operator wait + idle/stalled. Sessions
whose tool-call windows the collector did not trust have no split at all and appear as
"not attributable". `tool_top` names only each session's five most-used tools; the rest
is shown as "(not itemised)". See the docstring of `telemetry.py`.
