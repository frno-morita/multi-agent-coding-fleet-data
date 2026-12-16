"""Load the study's telemetry out of the northern-lights submodule.

The sessions come from ``analysis/corpus.tsv`` (scripts/build_corpus.py). The submodule
keeps its measurements under ``.aurora/``:

    stats.d/<session>.tsv   one file per agent session, ``key <TAB> value`` per line
                            (written by scripts/agent_stats.sh, decision D76)
    done/<task-id>          completion marker: owner, finished timestamp, flags
    tasks.d/<task-id>.tsv   the task row: id, dependencies, owned files, brief

plus the git history itself (one landing per commit on the integration branch) and,
in this repository, the derived tables under ``analysis/``: the decision records and
their timeline (scripts/decision_timeline.py), the citations between them
(scripts/decision_links.py) and the repository's size per day (scripts/repo_growth.py). Each loader returns a typed pandas DataFrame; the figure scripts never
parse a file themselves.

Conventions carried over from the collector:

* ``-`` means "no evidence", not zero, and is loaded as NaN. In particular the five
  timing columns that depend on tool-call windows (``tool_s``, ``tool_question_s``,
  ``stall_s``, ``stall_n``, ``llm_active_s``) are all NaN for a session whose windows
  the collector could not trust (its "shape guard"); only ``wall_s`` and ``idle_s``
  are known for those. ``timing_known`` flags the sessions that have the full split.
* ``tool_s`` *includes* ``tool_question_s``: a ``question`` call is the harness
  waiting for the operator. The derived columns separate the two:
      tool_exec_s      = tool_s - tool_question_s      tools actually running
      operator_wait_s  = tool_question_s               blocked on a question
  so that  wall = llm_active + tool_exec + operator_wait + stall + idle  (to the second).
* ``tool_top`` lists only each session's five most-used tools, so per-tool counts are
  a lower bound; the remainder is reported as ``(not itemised)``.
* Timestamps are UTC. ``day`` columns are calendar days in ``tz`` (UTC unless asked).
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd

from decision_timeline import BUCKETS

REPO_ROOT = Path(__file__).resolve().parent.parent
SUBMODULE = REPO_ROOT / "code" / "northern-lights"
ANALYSIS = REPO_ROOT / "analysis"
CORPUS = ANALYSIS / "corpus.tsv"          # scripts/build_corpus.py

TEXT = ["session", "aurora_session", "task", "task_source", "session_kind", "title",
        "model", "variant", "agent", "parent", "tool_top", "origin", "split_source"]
TIMES = ["claimed_at", "started", "ended", "cut_at"]

# ----------------------------------------------------------------------- vocabulary

#: Display name for each model that carries enough sessions to be a series of its
#: own; everything else is folded into "Other". Order here is legend order.
MODEL_NAMES = {
    "claude-opus-5": "Claude Opus 5",
    "moonshotai/Kimi-K3": "Kimi K3",
    "claude-fable-5": "Claude Fable 5",
}
MODEL_ORDER = [*MODEL_NAMES.values(), "Other"]

#: The wall-clock split, in stacking order: column -> label.
TIME_CLASSES = {
    "llm_active_s": "Model generating",
    "tool_exec_s": "Tools executing",
    "operator_wait_s": "Waiting on operator question",
    "idle_stall_s": "Idle between turns / stalled",
    "unattributed_s": "Not attributable",
}

#: Decision-record buckets (analysis/decision-buckets.tsv): code -> label, as defined in
#: scripts/decision_timeline.py. Two buckets are compared; the third is a residue of
#: records that fit neither, which the figures and the summary list but do not compare.
BUCKET_NAMES = {code: label for code, (_column, label) in BUCKETS.items()}
COORDINATION_BUCKET, PRODUCT_BUCKET, OTHER_BUCKET = BUCKET_NAMES  # the codes, in order

#: Categories of analysis/repo-growth.tsv, in stacking order: key -> label.
CODE_CLASSES = {
    "rust_product": "Rust, product code",
    "rust_test": "Rust, test code",
    "web_ui": "Web UI and shaders",
    "tooling": "Fleet tooling",
    "planning": "Plans, briefs and logs",
}

#: When the question-placement rule (D90) entered the agents' instructions: the
#: committer time of TOOL-168, commit 76e59e85 in the study repository.
QUESTION_PLACEMENT_UTC = "2026-08-14T07:03:58Z"

FAMILY_ORDER = ["Product phases 0–7", "File format (F)", "Fleet tooling (TOOL)", "Other"]


def task_family(task_id: str) -> str:
    """Group a task id by its prefix: 0.4g, F3a, TOOL-165, GATE/PERF-1/SETUP-2."""
    if re.match(r"^\d+\.\d+", task_id):
        return FAMILY_ORDER[0]
    if re.match(r"^F\d", task_id):
        return FAMILY_ORDER[1]
    if task_id.startswith("TOOL-"):
        return FAMILY_ORDER[2]
    return FAMILY_ORDER[3]


# -------------------------------------------------------------------------- sessions


def _read_stats_dir(path: Path) -> list[dict]:
    rows = []
    for file in sorted(path.glob("*.tsv")):
        row = {}
        for line in file.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("\t")
            if sep:
                row[key] = value
        if row:
            rows.append(row)
    return rows


def _read_wide_tsv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


def load_sessions(source: Path | str | None = None, tz: str = "UTC") -> pd.DataFrame:
    """One row per agent session.

    ``source`` is a wide TSV with one header row and one line per session (the default:
    ``analysis/corpus.tsv``, the corpus of the paper) or a ``stats.d`` directory.
    """
    source = Path(source) if source else CORPUS
    if not source.exists():
        sys.exit(f"{source} not found -- run: python scripts/build_corpus.py")
    rows = _read_stats_dir(source) if source.is_dir() else _read_wide_tsv(source)
    if not rows:
        sys.exit(f"no session rows in {source}")

    df = pd.DataFrame(rows).replace({"-": np.nan, "": np.nan})
    for col in TIMES:
        if col in df:
            df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
    for col in df.columns.difference(TEXT + TIMES):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["timing_known"] = df["tool_s"].notna() & df["llm_active_s"].notna()
    df["tool_exec_s"] = df["tool_s"] - df["tool_question_s"]
    df["operator_wait_s"] = df["tool_question_s"]
    df["idle_stall_s"] = df["idle_s"] + df["stall_s"].fillna(0)
    df["active_s"] = df["llm_active_s"] + df["tool_exec_s"]
    known = df[["llm_active_s", "tool_exec_s", "operator_wait_s", "idle_stall_s"]].sum(axis=1)
    df["unattributed_s"] = (df["wall_s"] - known).clip(lower=0).where(~df["timing_known"], 0.0)

    df["model_family"] = pd.Categorical(
        df["model"].map(MODEL_NAMES).fillna("Other"), categories=MODEL_ORDER, ordered=True
    )
    df["has_task"] = df["task"].notna()
    df["tokens_total"] = df[["tokens_input", "tokens_output"]].sum(axis=1)
    df["diff_lines"] = df["diff_ins"] + df["diff_del"]
    df["day"] = local_day(df["started"], tz)
    return df.sort_values("started").reset_index(drop=True)


def local_day(times: pd.Series, tz: str = "UTC") -> pd.Series:
    """Calendar day of each timestamp in ``tz``, as a naive midnight datetime."""
    return times.dt.tz_convert(tz).dt.tz_localize(None).dt.normalize()


def plot_time(times: pd.Series, tz: str = "UTC") -> pd.Series:
    """Timestamps as naive datetimes in ``tz``, which is what matplotlib's date axis wants."""
    return times.dt.tz_convert(tz).dt.tz_localize(None)


def tool_calls(sessions: pd.DataFrame) -> pd.DataFrame:
    """Long table ``session, model_family, tool, calls`` from the ``tool_top`` lists.

    Calls a session made outside its five listed tools appear as ``(not itemised)``.
    """
    out = []
    for row in sessions.itertuples():
        listed = 0
        for item in str(row.tool_top).split(",") if isinstance(row.tool_top, str) else []:
            tool, _, count = item.rpartition(":")
            if tool and count.isdigit():
                out.append((row.session, row.model_family, tool, int(count)))
                listed += int(count)
        rest = int(row.tool_calls or 0) - listed
        if rest > 0:
            out.append((row.session, row.model_family, "(not itemised)", rest))
    return pd.DataFrame(out, columns=["session", "model_family", "tool", "calls"])


def concurrency(sessions: pd.DataFrame) -> pd.Series:
    """Number of sessions open at each instant: a step series indexed by UTC time."""
    opens = pd.Series(1, index=sessions["started"])
    closes = pd.Series(-1, index=sessions["ended"].fillna(sessions["started"]))
    # At equal timestamps count the close first, so back-to-back sessions do not overlap.
    events = pd.concat([closes, opens]).sort_index(kind="stable")
    return events.cumsum().groupby(level=0).last()


# --------------------------------------------------------------------- board and git


def load_done(repo: Path | str | None = None, tz: str = "UTC") -> pd.DataFrame:
    """One row per completed task, from the ``.aurora/done/<id>`` markers."""
    repo = Path(repo) if repo else SUBMODULE
    rows = []
    for file in sorted((repo / ".aurora" / "done").iterdir()):
        if file.name.startswith(".") or not file.is_file():
            continue
        fields = {"task": file.name}
        for line in file.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition(":")
            if sep:
                fields[key.strip()] = value.strip()
        rows.append(fields)
    df = pd.DataFrame(rows)
    df["finished"] = pd.to_datetime(df["finished"], utc=True, errors="coerce")
    df["agent"] = df["owner"].str.split(".").str[0]
    df["forced"] = df["forced"].notna() if "forced" in df else False
    df["family"] = pd.Categorical(df["task"].map(task_family), FAMILY_ORDER, ordered=True)
    df["day"] = local_day(df["finished"], tz)
    return df.sort_values("finished").reset_index(drop=True)


def load_tasks(repo: Path | str | None = None) -> pd.DataFrame:
    """One row per task: id, dependency and owned-path counts, length of the brief."""
    repo = Path(repo) if repo else SUBMODULE
    rows = []
    for file in sorted((repo / ".aurora" / "tasks.d").glob("*.tsv")):
        parts = file.read_text(encoding="utf-8").rstrip("\n").split("\t")
        if len(parts) < 4:
            continue
        task, deps, files, brief = parts[0], parts[1], parts[2], "\t".join(parts[3:])
        rows.append({
            "task": task,
            "n_deps": 0 if deps in ("-", "") else len(deps.split(",")),
            "n_paths": 0 if files in ("-", "") else len(files.split(",")),
            "brief_chars": len(brief),
            "family": task_family(task),
        })
    return pd.DataFrame(rows)


def load_commits(repo: Path | str | None = None, rev: str = "HEAD", tz: str = "UTC") -> pd.DataFrame:
    """One row per commit reachable from ``rev`` in the submodule (empty if git fails)."""
    repo = Path(repo) if repo else SUBMODULE
    try:
        log = subprocess.run(
            ["git", "-C", str(repo), "log", "--format=%H%x09%cI%x09%s", rev],
            capture_output=True, text=True, encoding="utf-8", check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as err:
        print(f"warning: no git history from {repo} ({err}); commit series left empty",
              file=sys.stderr)
        log = ""
    rows = [line.split("\t", 2) for line in log.splitlines() if line.count("\t") >= 2]
    df = pd.DataFrame(rows, columns=["sha", "committed", "subject"])
    df["committed"] = pd.to_datetime(df["committed"], utc=True)
    df["day"] = local_day(df["committed"], tz)
    return df.sort_values("committed").reset_index(drop=True)


def _require_current_buckets(path, current: bool) -> None:
    """Stop if a derived decision table was written under another bucket scheme.

    The tables under analysis/ are only as current as the last run of the scripts that
    write them. After a change to analysis/decision-buckets.tsv they still carry the old
    codes, and a figure drawn from them would silently drop the records it cannot label.
    """
    if not current:
        sys.exit(f"{path} was not written with the current decision buckets "
                 f"({', '.join(BUCKET_NAMES)}) -- re-run: python scripts/decision_timeline.py "
                 f"&& python scripts/decision_links.py")


def load_decision_timeline(path: Path | str | None = None) -> pd.DataFrame:
    """Decision records per day by bucket, as written by scripts/decision_timeline.py."""
    path = Path(path) if path else ANALYSIS / "decision-timeline.tsv"
    if not path.exists():
        sys.exit(f"{path} not found -- run: python scripts/decision_timeline.py")
    df = pd.read_csv(path, sep="\t", parse_dates=["date"])
    _require_current_buckets(path, all(column in df for column, _label in BUCKETS.values()))
    return df.rename(columns={"date": "day"})


def _analysis_table(name: str, producer: str, path=None, **read_kw) -> pd.DataFrame:
    path = Path(path) if path else ANALYSIS / name
    if not path.exists():
        sys.exit(f"{path} not found -- run: python scripts/{producer}")
    return pd.read_csv(path, sep="\t", **read_kw)


def load_decision_records(path: Path | str | None = None) -> pd.DataFrame:
    """One row per decision record (analysis/decisions.tsv), with its bucket label."""
    df = _analysis_table("decisions.tsv", "decision_timeline.py", path, parse_dates=["date"])
    _require_current_buckets(path or ANALYSIS / "decisions.tsv",
                             df["bucket"].isin(list(BUCKET_NAMES)).all())
    df["number"] = df["id"].str[1:].astype(int)
    df["bucket_name"] = pd.Categorical(df["bucket"].map(BUCKET_NAMES),
                                       list(BUCKET_NAMES.values()), ordered=True)
    return df.rename(columns={"date": "day"}).sort_values("number").reset_index(drop=True)


def load_decision_links(path: Path | str | None = None) -> pd.DataFrame:
    """One row per citation between decision records (analysis/decision-links.tsv)."""
    df = _analysis_table("decision-links.tsv", "decision_links.py", path)
    codes = pd.concat([df["citing_bucket"], df["cited_bucket"]])
    _require_current_buckets(path or ANALYSIS / "decision-links.tsv",
                             codes.isin(list(BUCKET_NAMES)).all())
    for col in ("citing", "cited"):
        df[f"{col}_number"] = df[col].str[1:].astype(int)
    return df


def chain_depth(links: pd.DataFrame) -> dict:
    """Longest chain of earlier records behind each record id (absent = cites none)."""
    cites: dict = {}
    for row in links[links["earlier"] == 1].itertuples():
        cites.setdefault(row.citing, set()).add(row.cited)
    depth: dict = {}

    def walk(rid):
        if rid not in depth:
            depth[rid] = 1 + max(walk(c) for c in cites[rid]) if rid in cites else 0
        return depth[rid]

    for rid in list(cites):
        walk(rid)
    return depth


def load_repo_growth(path: Path | str | None = None) -> pd.DataFrame:
    """Repository size per day and category (analysis/repo-growth.tsv)."""
    return _analysis_table("repo-growth.tsv", "repo_growth.py", path, parse_dates=["day"])


def blocked_share(sessions: pd.DataFrame) -> float:
    """Operator-wait time as a fraction of wall time, over sessions with a timing split."""
    timed = sessions[sessions["timing_known"]]
    return timed["operator_wait_s"].sum() / timed["wall_s"].sum() if len(timed) else float("nan")


# --------------------------------------------------------------------------- bundle


class Telemetry:
    """Everything the figure scripts read, loaded on first use and then cached."""

    def __init__(self, repo=None, stats=None, tz="UTC", since=None, until=None, rev="HEAD"):
        self.repo = Path(repo) if repo else SUBMODULE
        self.stats = Path(stats) if stats else CORPUS
        self.tz, self.rev = tz, rev
        self.since = pd.Timestamp(since) if since else None
        self.until = pd.Timestamp(until) if until else None

    def _window(self, df: pd.DataFrame) -> pd.DataFrame:
        """Keep the rows whose ``day`` falls inside ``--since`` .. ``--until`` (inclusive)."""
        if self.since is not None:
            df = df[df["day"] >= self.since]
        if self.until is not None:
            df = df[df["day"] <= self.until]
        return df.reset_index(drop=True)

    @cached_property
    def sessions(self) -> pd.DataFrame:
        return self._window(load_sessions(self.stats, self.tz))

    @cached_property
    def done(self) -> pd.DataFrame:
        return self._window(load_done(self.repo, self.tz))

    @cached_property
    def tasks(self) -> pd.DataFrame:
        return load_tasks(self.repo)

    @cached_property
    def commits(self) -> pd.DataFrame:
        return self._window(load_commits(self.repo, self.rev, self.tz))

    @cached_property
    def decisions(self) -> pd.DataFrame:
        return self._window(load_decision_timeline())

    @cached_property
    def decision_records(self) -> pd.DataFrame:
        return self._window(load_decision_records())

    @cached_property
    def decision_links(self) -> pd.DataFrame:
        return load_decision_links()

    @cached_property
    def repo_growth(self) -> pd.DataFrame:
        return self._window(load_repo_growth())

    def days(self) -> pd.DatetimeIndex:
        """Every calendar day of the session corpus, including days with no sessions."""
        return pd.date_range(self.sessions["day"].min(), self.sessions["day"].max(), freq="D")


def add_arguments(parser) -> None:
    """Command-line options shared by every script that reads the telemetry."""
    group = parser.add_argument_group("data")
    group.add_argument("--repo", default=str(SUBMODULE), help="study repository (the submodule)")
    group.add_argument("--stats", help="session rows: a stats.d directory or a wide TSV such as "
                                       "stats-all.tsv (default: analysis/corpus.tsv)")
    group.add_argument("--rev", default="HEAD", help="submodule revision for the commit history")
    group.add_argument("--tz", default="UTC", help="time zone for calendar days, e.g. Europe/Stockholm")
    group.add_argument("--since", help="first day to include, YYYY-MM-DD")
    group.add_argument("--until", help="last day to include, YYYY-MM-DD")


def from_arguments(args) -> Telemetry:
    return Telemetry(repo=args.repo, stats=args.stats, tz=args.tz,
                     since=args.since, until=args.until, rev=args.rev)
