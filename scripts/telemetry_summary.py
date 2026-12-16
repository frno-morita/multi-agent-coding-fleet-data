#!/usr/bin/env python3
"""Headline numbers of the telemetry corpus, recomputed from the submodule.

Prints the figures the manuscript quotes (sessions, token totals, the wall-clock
split, operator-wait concentration, throughput) and writes them to
``analysis/telemetry-summary.tsv``, so that a number in the text can be traced to a
row here and re-derived after the submodule moves.

    python scripts/telemetry_summary.py
    python scripts/telemetry_summary.py --stats stats-all.tsv --until 2026-08-19
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pandas as pd  # noqa: E402

import telemetry  # noqa: E402
from telemetry import (COORDINATION_BUCKET, OTHER_BUCKET, QUESTION_PLACEMENT_UTC,  # noqa: E402
                       TIME_CLASSES, blocked_share, concurrency)


def summarise(data) -> list[tuple]:
    """Rows of (metric, value, unit, basis)."""
    s = data.sessions
    timed = s[s["timing_known"]]
    rows = []

    def add(metric, value, unit="", basis=""):
        rows.append((metric, value, unit, basis))

    n = len(s)
    add("sessions", n, "", "telemetry rows")
    add("first session day", s["day"].min().date().isoformat(), "", data.tz)
    add("last session day", s["day"].max().date().isoformat(), "", data.tz)
    add("calendar days spanned", len(data.days()), "days")
    per_day = s.groupby("day").size()
    add("busiest day", per_day.idxmax().date().isoformat(), "", f"{per_day.max()} sessions started")
    per_hour = s.groupby(s["started"].dt.floor("h")).size()
    add("most sessions started in one clock hour", int(per_hour.max()), "sessions",
        per_hour.idxmax().strftime("%Y-%m-%d %H:00 UTC"))
    hours = pd.date_range(s["started"].min().floor("h"), s["ended"].max().floor("h"), freq="h")
    starts, ends = s["started"].to_numpy(), s["ended"].to_numpy()
    active = pd.Series([((starts < h + pd.Timedelta(hours=1)) & (ends >= h)).sum() for h in hours],
                       index=hours)
    add("most sessions open during one clock hour", int(active.max()), "sessions",
        active.idxmax().strftime("%Y-%m-%d %H:00 UTC"))
    open_now = concurrency(s)
    add("peak sessions open at once", int(open_now.max()), "sessions",
        open_now.idxmax().strftime("%Y-%m-%d %H:%M UTC"))
    for model, count in s["model_family"].value_counts().items():
        if count:
            add(f"sessions: {model}", int(count), "", f"{100 * count / n:.1f}% of sessions")

    wall_h = s["wall_s"].sum() / 3600
    add("wall time, all sessions", round(wall_h, 1), "h")
    for column, label in TIME_CLASSES.items():
        hours = s[column].sum() / 3600
        add(f"wall time: {label.lower()}", round(hours, 1), "h", f"{100 * hours / wall_h:.1f}% of wall")
    add("sessions without a trusted timing split", int((~s["timing_known"]).sum()), "",
        "collector shape guard")
    add("median session wall time", round(s["wall_s"].median() / 60, 1), "min")
    add("median tool-execution time per session", round(timed["tool_exec_s"].median() / 60, 1), "min",
        f"n = {len(timed)}")
    add("tool execution, share of active time", round(100 * timed["tool_exec_s"].sum()
                                                       / timed["active_s"].sum(), 1), "%",
        "sum over sessions")

    wait = timed["operator_wait_s"].sort_values(ascending=False)
    add("operator-wait time held by the 10 longest waits", round(100 * wait.head(10).sum() / wait.sum(), 1),
        "%", f"of {wait.sum() / 3600:.1f} h")
    add("sessions that waited over 1 h on a question", int((wait > 3600).sum()))
    add("operator messages", int(s["msgs_user"].sum()), "", f"median {s['msgs_user'].median():g} per session")

    for column, label in [("tokens_input", "uncached input"), ("tokens_output", "output"),
                          ("cache_read", "cache read"), ("cache_write", "cache write")]:
        add(f"tokens: {label}", round(s[column].sum() / 1e6, 2), "M")
    turns = s["msgs_assistant"].sum()
    prompt = s[["tokens_input", "cache_read", "cache_write"]].sum().sum()
    add("assistant turns", int(turns))
    add("mean prompt size per assistant turn", round(prompt / turns / 1000, 1), "K tokens",
        "(input + cache read + cache write) / turns")
    add("median peak context per session", round(s["peak_context"].median() / 1000, 1), "K tokens")
    add("estimated pay-as-you-go cost", round(s["cost_est"].sum(), 2), "USD",
        f"plus {s['sub_cost_est'].sum():.2f} in subagents")

    calls, errors = s["tool_calls"].sum(), s["tool_errors"].sum()
    add("tool calls", int(calls), "", f"median {s['tool_calls'].median():g} per session")
    add("tool errors", int(errors), "", f"{100 * errors / calls:.2f}% of calls")
    by_tool = telemetry.tool_calls(s).groupby("tool")["calls"].sum().sort_values(ascending=False)
    for tool in by_tool.index[:3]:
        add(f"tool calls: {tool}", int(by_tool[tool]), "", f"{100 * by_tool[tool] / calls:.1f}% of calls")

    refusals = s["done_refusals"].dropna()
    if len(refusals):
        add("sessions landing on the first attempt", round(100 * (refusals == 0).mean(), 1), "%",
            f"n = {len(refusals)} sessions with landing events")
    diff = s.dropna(subset=["diff_lines"])
    add("lines inserted / deleted", f"{int(diff['diff_ins'].sum())} / {int(diff['diff_del'].sum())}", "",
        f"n = {len(diff)} sessions with a recorded diff")

    done, tasks, commits = data.done, data.tasks, data.commits
    add("tasks on the board", len(tasks), "", "tasks.d rows at the checked-out revision")
    add("tasks completed", len(done), "", f"{int(done['forced'].sum())} forced")
    add("distinct agent names completing tasks", int(done["agent"].nunique()))
    add("mean task brief length", round(tasks["brief_chars"].mean()), "chars",
        f"median {tasks['brief_chars'].median():.0f}")
    if len(commits):
        add("commits", len(commits), "", f"reachable from {data.rev}")
        add("most commits in one day", int(commits.groupby("day").size().max()), "",
            commits.groupby("day").size().idxmax().date().isoformat())
    cut = pd.Timestamp(QUESTION_PLACEMENT_UTC)
    before, after = timed[timed["started"] < cut], timed[timed["started"] >= cut]
    if len(before) and len(after):
        basis = f"rule at {QUESTION_PLACEMENT_UTC}; sessions with a timing split"
        add("blocked on questions, sessions started before the rule",
            round(100 * blocked_share(before), 1), "% of wall", f"n = {len(before)}; {basis}")
        add("blocked on questions, sessions started after the rule",
            round(100 * blocked_share(after), 1), "% of wall", f"n = {len(after)}")
        long_waits = before[before["operator_wait_s"] > 5 * 3600]
        if len(long_waits):
            night = long_waits[long_waits["day"] == long_waits.groupby("day").size().idxmax()]
            add("blocked before the rule, worst night removed",
                round(100 * blocked_share(before.drop(night.index)), 1), "% of wall",
                f"without {len(night)} sessions started {night['day'].iloc[0].date()} "
                f"({night['operator_wait_s'].sum() / 3600:.1f} h waiting)")
        for model in telemetry.MODEL_ORDER:
            b, a = before[before["model_family"] == model], after[after["model_family"] == model]
            if len(b) >= 10 and len(a) >= 10:
                add(f"blocked before -> after: {model}",
                    f"{100 * blocked_share(b):.1f} -> {100 * blocked_share(a):.1f}", "% of wall",
                    f"n = {len(b)} -> {len(a)}")

    try:
        records, links = data.decision_records, data.decision_links
    except SystemExit as missing:
        print(f"note: decision tables skipped ({missing})", file=sys.stderr)
    else:
        depth = telemetry.chain_depth(links)
        citing = set(links.loc[links["earlier"] == 1, "citing"])
        add("decision records", len(records))
        for code, label in telemetry.BUCKET_NAMES.items():
            r = records[records["bucket"] == code]
            if not len(r):
                continue
            if code == OTHER_BUCKET:  # too few to compare: name them
                add(f"decision records: {label.lower()}", len(r), "", " ".join(r["id"]))
                continue
            add(f"decision records: {label.lower()}", len(r))
            add(f"  citing a measurement ({code})", round(100 * r["cites_measurement"].mean(), 1), "%",
                f"{int(r['cites_measurement'].sum())} of {len(r)}")
            add(f"  citing an earlier record ({code})", round(100 * r["id"].isin(citing).mean(), 1), "%",
                f"{int(r['id'].isin(citing).sum())} of {len(r)}")
            add(f"  median citation-chain depth ({code})",
                float(r["id"].map(depth).fillna(0).median()), "records",
                f"max {int(r['id'].map(depth).fillna(0).max())}")
        coordination = (records[records["bucket"] == COORDINATION_BUCKET].groupby("day").size()
                        .asfreq("D", fill_value=0))
        if len(coordination) > 1:
            pair = coordination.rolling(2).sum()
            end = pair.idxmax()
            start = end - pd.Timedelta(days=1)
            add("coordination records before the busiest two consecutive days",
                int(coordination[coordination.index < start].sum()), "",
                f"from {records['day'].min().date()}")
            add("coordination records in the busiest two consecutive days", int(pair.max()), "",
                f"{start.date()} and {end.date()}")
            add("coordination records after those two days", int(coordination[coordination.index > end].sum()),
                "", f"through {records['day'].max().date()}")

    try:
        growth = data.repo_growth
    except SystemExit as missing:
        print(f"note: repository growth skipped ({missing})", file=sys.stderr)
    else:
        last = growth[growth["day"] == growth["day"].max()].set_index("category")
        add("Rust lines at the last measured commit",
            int(last.loc[["rust_product", "rust_test"], "lines"].sum()), "lines",
            f"{int(last.loc['rust_test', 'lines'])} in test code; commit {last['commit'].iloc[0]}")
        add("Rust #[test] functions at the last measured commit", int(last["rust_tests"].iloc[0]))
    return rows


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", default=str(telemetry.ANALYSIS / "telemetry-summary.tsv"))
    telemetry.add_arguments(parser)
    args = parser.parse_args(argv)

    rows = summarise(telemetry.from_arguments(args))
    width = max(len(r[0]) for r in rows)
    for metric, value, unit, basis in rows:
        print(f"{metric:{width}s}  {str(value):>12s} {unit:9s} {basis}")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, delimiter="\t", lineterminator="\n")
        writer.writerow(["metric", "value", "unit", "basis"])
        writer.writerows(rows)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
