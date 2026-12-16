#!/usr/bin/env python3
"""Recompute the telemetry figures that the paper quotes but that
analysis/telemetry-summary.tsv does not yet carry.

Written while the body of the draft was regrouped under RQ1-RQ4 (9 Dec 2026).
It reads ``analysis/corpus.tsv`` (the 611 sessions, scripts/build_corpus.py), the rows
under ``analysis/missing-sessions`` for the closing check, and ``stats-all.tsv`` for its
first three lines. It needs only the standard library and runs without the submodule:

    python scripts/draft_recheck.py            # -> analysis/draft-recheck.tsv

The corpus is that of telemetry-summary.tsv. The one row of stats-all.tsv that was started
in the window but is not at the study-end commit (``EXCLUDED`` below; the uncommitted
benchmark/menu session of 19 Aug) is in neither.

Conventions follow scripts/telemetry.py: ``-`` is "no evidence" (not zero);
``tool_s`` includes ``tool_question_s``; a session has a *timing split* when
both ``tool_s`` and ``llm_active_s`` are present. "Waiting" is
``tool_question_s``. "Idle" is ``idle_s`` alone unless a row says idle+stall.

Every row of the output names its basis. Where a figure repeats a row of
telemetry-summary.tsv it is there as a cross-check, marked "(= TS)".
"""

from __future__ import annotations

import csv
import statistics as st
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from build_corpus import late_rows, read_tsv

ROOT = Path(__file__).resolve().parent.parent
EXPORT = ROOT / "stats-all.tsv"
SOURCE = ROOT / "analysis" / "corpus.tsv"
OUTPUT = ROOT / "analysis" / "draft-recheck.tsv"

WINDOW = (datetime(2026, 8, 5, tzinfo=timezone.utc), datetime(2026, 8, 20, tzinfo=timezone.utc))
EXCLUDED = "ses_fe6851689ffe"            # prefix of the one window row not in stats.d
RULE = datetime(2026, 8, 14, 7, 3, 58, tzinfo=timezone.utc)   # telemetry.QUESTION_PLACEMENT_UTC
CALENDAR_CUT = datetime(2026, 8, 13, tzinfo=timezone.utc)      # the summary's era boundary
PHASES = [("loose running, 5-9 Aug", datetime(2026, 8, 5, tzinfo=timezone.utc), datetime(2026, 8, 10, tzinfo=timezone.utc)),
          ("hardening, 10-11 Aug", datetime(2026, 8, 10, tzinfo=timezone.utc), datetime(2026, 8, 12, tzinfo=timezone.utc)),
          ("steady running, 12-19 Aug", datetime(2026, 8, 12, tzinfo=timezone.utc), datetime(2026, 8, 20, tzinfo=timezone.utc))]
MODELS = {"claude-opus-5": "Claude Opus 5", "moonshotai/Kimi-K3": "Kimi K3", "claude-fable-5": "Claude Fable 5"}

OUT: list[tuple[str, str, str, str]] = []


def emit(metric, value, unit="", basis=""):
    OUT.append((metric, str(value), unit, basis))


def when(text):
    return None if text in ("", "-", None) else datetime.fromisoformat(text.replace("Z", "+00:00"))


def num(row, key):
    try:
        return float(row.get(key, "-"))
    except (TypeError, ValueError):
        return None


def known(row):
    return num(row, "tool_s") is not None and num(row, "llm_active_s") is not None


def wait(row):
    return num(row, "tool_question_s") or 0.0


def idle(row):
    return num(row, "idle_s") or 0.0


def stall(row):
    return num(row, "stall_s") or 0.0


def wall(rows):
    return sum(num(r, "wall_s") or 0.0 for r in rows)


def pct(part, whole):
    return f"{100 * part / whole:.1f}" if whole else "nan"


def rank(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(x, y):
    rx, ry = rank(x), rank(y)
    n = len(rx)
    mx, my = sum(rx) / n, sum(ry) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    return sxy / (sxx * syy) ** 0.5


def model_mix(rows):
    c = Counter(MODELS.get(r["model"], "Other") for r in rows)
    return ", ".join(f"{name} {c[name]}" for name in [*MODELS.values(), "Other"] if c[name])


def main():
    rows, study = read_tsv(EXPORT), read_tsv(SOURCE)
    window = [r for r in rows if when(r["started"]) and WINDOW[0] <= when(r["started"]) < WINDOW[1]]
    timed = [r for r in study if known(r)]

    # ---------------------------------------------------------------- corpus
    emit("rows in stats-all.tsv", len(rows), "", f"all rows, to {max(r['started'] for r in rows)[:10]}")
    emit("rows started in the window", len(window), "", "5-19 Aug UTC")
    for r in window:
        if r["session"].startswith(EXCLUDED):
            emit("window row excluded", r["session"][:16] + "...", "",
                 f"started {r['started']}, {r['model']}, wall {float(r['wall_s']) / 3600:.2f} h, title '{r['title']}'")
    emit("study rows", len(study), "", "(= TS sessions)")
    emit("wall time, study rows", f"{wall(study) / 3600:.1f}", "h", "(= TS)")
    emit("waiting on operator questions", f"{sum(map(wait, study)) / 3600:.1f}", "h",
         f"{pct(sum(map(wait, study)), wall(study))}% of all wall (= TS); {pct(sum(map(wait, study)), wall(timed))}% of wall of sessions with a timing split")
    emit("sessions with a timing split", len(timed), "", f"{len(study) - len(timed)} without")
    untimed = [r for r in study if not known(r)]
    emit("sessions without a timing split, by start day", "; ".join(f"{d} {n}" for d, n in sorted(Counter(r["started"][:10] for r in untimed).items())), "",
         f"models: {model_mix(untimed)}; wall {wall(untimed) / 3600:.1f} h")

    # ---------------------------------------------------------------- phases
    for name, a, b in PHASES:
        rs = [r for r in study if a <= when(r["started"]) < b]
        ks = [r for r in rs if known(r)]
        emit(f"phase: {name}: sessions", len(rs), "", model_mix(rs))
        emit(f"phase: {name}: wall time", f"{wall(rs) / 3600:.1f}", "h", "booked to session start")
        emit(f"phase: {name}: waiting on operator questions", f"{sum(map(wait, rs)) / 3600:.1f}", "h", f"{pct(sum(map(wait, rs)), wall(rs))}% of the phase's wall")
        emit(f"phase: {name}: median session wall time", f"{st.median(num(r, 'wall_s') for r in rs) / 60:.1f}", "min", "")
        emit(f"phase: {name}: median wait per session", f"{st.median(map(wait, ks)):.0f}", "s", f"n = {len(ks)} with a timing split")
    days = sorted({r["started"][:10] for r in study})
    for d in days:
        rs = [r for r in study if r["started"][:10] == d]
        emit(f"day {d}", len(rs), "sessions", f"wall {wall(rs) / 3600:.1f} h; waiting {sum(map(wait, rs)) / 3600:.1f} h; {model_mix(rs)}")

    # ---------------------------------------------------- the night of 12 Aug
    d12 = [r for r in study if r["started"][:10] == "2026-08-12"]
    nine = sorted((r for r in d12 if wait(r) > 5 * 3600), key=lambda r: r["started"])
    emit("12 Aug: sessions started", len(d12), "", f"waiting {sum(map(wait, d12)) / 3600:.1f} h = {pct(sum(map(wait, d12)), sum(map(wait, study)))}% of all waiting")
    emit("12 Aug: sessions that waited over 5 h", len(nine), "", f"waiting {sum(map(wait, nine)) / 3600:.1f} h = {pct(sum(map(wait, nine)), sum(map(wait, study)))}% of all waiting (= TS)")
    emit("12 Aug: those sessions started", f"{nine[0]['started'][11:19]} to {nine[-1]['started'][11:19]}", "UTC", f"ended {min(r['ended'] for r in nine)[5:19]} to {max(r['ended'] for r in nine)[5:19]}")
    emit("12 Aug: those sessions, model", model_mix(nine), "", "tasks: " + ", ".join(r["task"] for r in nine))
    emit("12 Aug: those sessions, recorded diff", f"{min(int(num(r, 'diff_files')) for r in nine)}-{max(int(num(r, 'diff_files')) for r in nine)} files", "",
         f"{min(int(num(r, 'diff_ins')) for r in nine)}-{max(int(num(r, 'diff_ins')) for r in nine)} inserted lines; operator messages per session: {sorted({int(num(r, 'msgs_user')) for r in nine})}")
    emit("12 Aug: wait per session, those sessions", f"{min(map(wait, nine)) / 3600:.1f}-{max(map(wait, nine)) / 3600:.1f}", "h", f"their wall time {wall(nine) / 3600:.1f} h")
    rest = [r for r in study if when(r["started"]) >= PHASES[2][1] and r not in nine]
    emit("phase: steady running without those sessions: waiting", f"{sum(map(wait, rest)) / 3600:.1f}", "h", f"{pct(sum(map(wait, rest)), wall(rest))}% of {wall(rest) / 3600:.1f} h wall; n = {len(rest)}")
    long_waits = Counter(r["started"][:10] for r in study if wait(r) > 3600)
    emit("sessions that waited over 1 h, by start day", "; ".join(f"{d} {n}" for d, n in sorted(long_waits.items())), "", f"{sum(n for d, n in long_waits.items())} in all; {sum(1 for r in study if wait(r) > 3600 and when(r['started']) >= RULE)} started after the question-placement rule")
    with_task = [r for r in study if r["task"] not in ("-", "")]
    emit("waiting in task-attributed sessions", f"{sum(map(wait, with_task)) / 3600:.1f}", "h", f"{pct(sum(map(wait, with_task)), sum(map(wait, study)))}% of all waiting; {sum(map(wait, study)) / 3600 - sum(map(wait, with_task)) / 3600:.1f} h in sessions with no task")

    # ------------------------------------------------------------ distribution
    waits = sorted(map(wait, study), reverse=True)
    total = sum(waits)
    emit("waiting held by the 10 longest waits", pct(sum(waits[:10]), total), "%", "(= TS)")
    emit("waiting held by the 20 longest waits", pct(sum(waits[:20]), total), "%", "")
    tw = [wait(r) for r in timed]
    emit("median wait per session", f"{st.median(tw):.0f}", "s", f"n = {len(tw)} with a timing split")
    emit("sessions that never waited", sum(1 for x in tw if x == 0), "", f"of {len(tw)}")
    emit("median wait among sessions that waited", f"{st.median(x for x in tw if x > 0):.0f}", "s", f"n = {sum(1 for x in tw if x > 0)}")
    emit("sessions that waited over 1 h", sum(1 for x in tw if x > 3600), "", "(= TS)")
    pairs = [(num(r, "msgs_user"), wait(r)) for r in timed if num(r, "msgs_user") is not None]
    emit("wait vs operator messages in the session", f"{spearman(*zip(*pairs)):+.2f}", "Spearman rho", f"n = {len(pairs)}")
    pairs = [(num(r, "diff_ins"), wait(r)) for r in timed if num(r, "diff_ins") is not None]
    emit("wait vs inserted lines", f"{spearman(*zip(*pairs)):+.2f}", "Spearman rho", f"n = {len(pairs)} with a timing split and a recorded diff")
    pairs = [(num(r, "diff_ins"), num(r, "wall_s")) for r in study if num(r, "diff_ins") is not None]
    emit("session wall time vs inserted lines", f"{spearman(*zip(*pairs)):+.2f}", "Spearman rho", f"n = {len(pairs)} with a recorded diff")
    emit("operator messages", f"{sum(num(r, 'msgs_user') or 0 for r in study):.0f}", "", "(= TS)")

    # ---------------------------------------------- question placement (RQ2b)
    before = [r for r in timed if when(r["started"]) < RULE]
    after = [r for r in timed if when(r["started"]) >= RULE]
    for label, rs in (("before the rule", before), ("after the rule", after)):
        w = wall(rs)
        emit(f"waiting, sessions started {label}", pct(sum(map(wait, rs)), w), "% of wall", f"n = {len(rs)} with a timing split (= TS)")
        emit(f"idle between turns, sessions started {label}", pct(sum(map(idle, rs)), w), "% of wall", f"n = {len(rs)}; idle_s only")
        emit(f"stalled, sessions started {label}", pct(sum(map(stall, rs)), w), "% of wall", "stall_s; recorded from 13 Aug only")
        emit(f"waiting plus idle, sessions started {label}", pct(sum(map(wait, rs)) + sum(map(idle, rs)), w), "% of wall", f"n = {len(rs)}")
    idles = sorted(after, key=idle, reverse=True)
    idle_after = sum(map(idle, after))
    emit("idle after the rule", f"{idle_after / 3600:.1f}", "h", f"{pct(sum(map(idle, idles[:5])), idle_after)}% held by the 5 sessions with the most idle time; median idle per session {st.median(map(idle, after)):.0f} s; {sum(1 for r in after if idle(r) > 600)} sessions idle for over 10 min")
    emit("idle after the rule: the 5 sessions with the most idle time", "; ".join(f"{r['started'][5:16]} {MODELS.get(r['model'], 'Other')} {idle(r) / 3600:.2f} h" for r in idles[:5]), "", "start (UTC), model, idle")
    emit("idle time, all study rows", f"{sum(map(idle, study)) / 3600:.1f}", "h", f"stalled {sum(map(stall, study)) / 3600:.1f} h; together {(sum(map(idle, study)) + sum(map(stall, study))) / 3600:.1f} h (= TS)")
    emit("longest session", f"{max(num(r, 'wall_s') for r in study) / 3600:.1f}", "h", "wall time")
    for model, name in MODELS.items():
        b = [r for r in before if r["model"] == model]
        a = [r for r in after if r["model"] == model]
        emit(f"waiting before -> after: {name}", f"{pct(sum(map(wait, b)), wall(b))} -> {pct(sum(map(wait, a)), wall(a))}", "% of wall", f"n = {len(b)} -> {len(a)} (= TS)")
        emit(f"idle before -> after: {name}", f"{pct(sum(map(idle, b)), wall(b))} -> {pct(sum(map(idle, a)), wall(a))}", "% of wall", f"n = {len(b)} -> {len(a)}")
        emit(f"waiting plus idle before -> after: {name}", f"{pct(sum(map(wait, b)) + sum(map(idle, b)), wall(b))} -> {pct(sum(map(wait, a)) + sum(map(idle, a)), wall(a))}", "% of wall", f"n = {len(b)} -> {len(a)}")
    b_all = [r for r in study if when(r["started"]) < RULE]
    a_all = [r for r in study if when(r["started"]) >= RULE]
    emit("sessions started before the rule", len(b_all), "", model_mix(b_all) + " (all sessions, with or without a timing split)")
    emit("sessions started after the rule", len(a_all), "", model_mix(a_all))
    emit("operator messages per session, before -> after the rule", f"{sum(num(r, 'msgs_user') or 0 for r in b_all) / len(b_all):.2f} -> {sum(num(r, 'msgs_user') or 0 for r in a_all) / len(a_all):.2f}", "mean", f"n = {len(b_all)} -> {len(a_all)}")
    cb = [r for r in study if when(r["started"]) < CALENDAR_CUT]
    ca = [r for r in study if when(r["started"]) >= CALENDAR_CUT]
    emit("sensitivity: calendar cut at 13 Aug 00:00 UTC, waiting before -> after", f"{pct(sum(map(wait, cb)), wall(cb))} -> {pct(sum(map(wait, ca)), wall(ca))}", "% of wall", f"n = {len(cb)} -> {len(ca)}; all sessions, all wall")
    between = [r for r in study if CALENDAR_CUT <= when(r["started"]) < RULE]
    emit("sessions started between the two cuts", len(between), "", model_mix(between))

    # ------------------------------------------------------ command fusion
    opus_b = [r for r in study if r["model"] == "claude-opus-5" and when(r["started"]) < CALENDAR_CUT]
    opus_a = [r for r in study if r["model"] == "claude-opus-5" and when(r["started"]) >= CALENDAR_CUT]
    emit("fusion comparison: Claude Opus 5 sessions before / from 13 Aug", f"{len(opus_b)} / {len(opus_a)}", "", "later group by start day: " + "; ".join(f"{d} {n}" for d, n in sorted(Counter(r["started"][:10] for r in opus_a).items())))
    for key, unit in (("tool_calls", "calls"), ("peak_context", "tokens"), ("cost_est", "USD, estimated"), ("wall_s", "s"), ("tokens_output", "tokens"), ("diff_ins", "lines")):
        vb = [num(r, key) for r in opus_b if num(r, key) is not None]
        va = [num(r, key) for r in opus_a if num(r, key) is not None]
        emit(f"fusion comparison: median {key}", f"{st.median(vb):g} -> {st.median(va):g}", unit, f"n = {len(vb)} -> {len(va)}")

    # The first fusion (TOOL-76, start/finish) shipped in the session that carries that task;
    # compare task-attributed Claude Opus 5 sessions started before and after that session ended.
    # The same boundary is four hours after the first session under the migrated layer, so this
    # comparison also spans the migration.
    t76 = [r for r in study if "TOOL-76" in r["task"].split(",")]
    cut76 = max(r["ended"] for r in t76)
    opus_task = [r for r in study if r["model"] == "claude-opus-5" and r["task"] not in ("-", "")]
    f_b = [r for r in opus_task if r["started"] < cut76]
    f_a = [r for r in opus_task if r["started"] >= cut76]
    emit("first fusion (TOOL-76): its session ended", cut76, "UTC", "task-attributed Claude Opus 5 sessions started before / after: " + f"{len(f_b)} / {len(f_a)}")
    for key, unit in (("tool_calls", "calls"), ("peak_context", "tokens"), ("cost_est", "USD, estimated"), ("wall_s", "s")):
        vb = [num(r, key) for r in f_b if num(r, key) is not None]
        va = [num(r, key) for r in f_a if num(r, key) is not None]
        emit(f"first fusion: median {key}", f"{st.median(vb):g} -> {st.median(va):g}", unit, f"n = {len(vb)} -> {len(va)}")
    for model, name in MODELS.items():
        rs = [r for r in study if r["model"] == model and num(r, "tool_calls") is not None and num(r, "peak_context") is not None]
        emit(f"peak context vs tool calls per session: {name}", f"{spearman([num(r, 'tool_calls') for r in rs], [num(r, 'peak_context') for r in rs]):+.2f}", "Spearman rho", f"n = {len(rs)}")
    rs = [r for r in study if num(r, "tool_calls") is not None and num(r, "peak_context") is not None]
    emit("peak context vs tool calls per session: all models", f"{spearman([num(r, 'tool_calls') for r in rs], [num(r, 'peak_context') for r in rs]):+.2f}", "Spearman rho", f"n = {len(rs)}; pooled across vendors, whose context sizes differ")

    # --------------------------------------------------------------- landing
    landed = [r for r in study if num(r, "done_refusals") is not None]
    emit("sessions with landing events recorded", len(landed), "", f"earliest started {min(r['started'] for r in landed)}; {model_mix(landed)}")
    emit("sessions landing without a refusal", sum(1 for r in landed if num(r, "done_refusals") == 0), "", f"{pct(sum(1 for r in landed if num(r, 'done_refusals') == 0), len(landed))}% of {len(landed)} (= TS)")
    emit("refusals in all", f"{sum(num(r, 'done_refusals') for r in landed):.0f}", "", "per session: " + ", ".join(f"{k}:{v}" for k, v in sorted(Counter(int(num(r, 'done_refusals')) for r in landed).items())))
    for model, name in MODELS.items():
        rs = [r for r in landed if r["model"] == model]
        emit(f"landing without a refusal: {name}", pct(sum(1 for r in rs if num(r, "done_refusals") == 0), len(rs)), "%", f"n = {len(rs)}; mean refusals {sum(num(r, 'done_refusals') for r in rs) / len(rs):.2f}")
    late = [r for r in study if r["started"][:10] >= "2026-08-14"]
    emit("sessions started from 14 Aug", len(late), "", f"{len([r for r in late if num(r, 'done_refusals') is not None])} with landing events")

    # ------------------------------------------------------------ fleet size
    events = []
    for r in study:
        s = when(r["started"])
        events += [(s, 1), (when(r["ended"]) or s, -1)]
    events.sort(key=lambda e: (e[0], e[1]))
    open_now, last, held, peak_by_day = 0, events[0][0], Counter(), Counter()
    for t, d in events:
        held[open_now] += (t - last).total_seconds()
        last = t
        open_now += d
        day = t.strftime("%Y-%m-%d")
        peak_by_day[day] = max(peak_by_day[day], open_now)
    span = (events[-1][0] - events[0][0]).total_seconds()
    emit("span from first session start to last session end", f"{span / 3600:.1f}", "h", "")
    emit("sessions open at once, time-weighted mean", f"{sum(k * v for k, v in held.items()) / span:.2f}", "", "over the span")
    emit("peak sessions open at once", max(held), "", "(= TS)")
    for k in (1, 2, 5, 8):
        t = sum(v for n, v in held.items() if n >= k)
        emit(f"time with {k} or more sessions open", f"{t / 3600:.1f}", "h", f"{pct(t, span)}% of the span")
    emit("time with no session open", f"{held[0] / 3600:.1f}", "h", f"{pct(held[0], span)}% of the span")
    emit("time with exactly k sessions open", "; ".join(f"{k}: {pct(held[k], span)}%" for k in sorted(held) if k >= 0 and held[k] > 0), "", "share of the span")
    acc, quantiles = 0.0, {}
    for k in sorted(k for k in held if k >= 0):
        acc += held[k]
        for q in (0.5, 0.9):
            if q not in quantiles and acc >= q * span:
                quantiles[q] = k
    emit("sessions open at once, time-weighted median / 90th percentile", f"{quantiles[0.5]} / {quantiles[0.9]}", "", "over the span")
    started, share, peak = [], [], []
    for d in days:
        rs = [r for r in study if r["started"][:10] == d]
        ks = [r for r in rs if known(r)]
        started.append(len(rs))
        share.append(sum(map(wait, ks)) / wall(ks))
        peak.append(peak_by_day[d])
    emit("daily waiting share vs sessions started that day", f"{spearman(started, share):+.2f}", "Spearman rho", f"n = {len(days)} days; all sessions counted; share over sessions with a timing split")
    emit("daily waiting share vs peak sessions open that day", f"{spearman(peak, share):+.2f}", "Spearman rho", f"n = {len(days)} days")
    keep = [i for i, d in enumerate(days) if d != "2026-08-12"]
    emit("the same without 12 Aug: sessions started / peak open", f"{spearman([started[i] for i in keep], [share[i] for i in keep]):+.2f} / {spearman([peak[i] for i in keep], [share[i] for i in keep]):+.2f}", "Spearman rho", f"n = {len(keep)} days")

    # --------------------------------------------------- instrument, resources
    emit("task attribution of the session row", "; ".join(f"{k} {v}" for k, v in Counter(r["task_source"] for r in study).most_common()), "", "task_source; '-' = no task")
    attributed = [r for r in study if r["task"] not in ("-", "")]
    tasks = Counter(t for r in attributed for t in r["task"].split(","))
    emit("task-attributed sessions", len(attributed), "", f"{sum(1 for r in attributed if ',' in r['task'])} attributed to more than one task")
    emit("distinct task ids among task-attributed sessions", len(tasks), "", f"{sum(1 for v in tasks.values() if v > 1)} ids appear in more than one session")
    emit("session_kind", "; ".join(f"{k} {v}" for k, v in Counter(r["session_kind"] for r in study).most_common()), "", "'-' = not recorded (field exists from 14 Aug)")
    emit("reasoning-effort variant", "; ".join(f"{k} {v}" for k, v in Counter(r["variant"] for r in study).most_common()), "", "'-' = not recorded")
    emit("sessions with a recorded diff", sum(1 for r in study if num(r, "diff_ins") is not None), "", "")
    emit("sessions with a context compaction", sum(1 for r in study if (num(r, "compactions") or 0) > 0), "", "")
    late_tasks = [r for r in late if r["task"] not in ("-", "")]
    emit("task-attributed sessions from 14 Aug with a TOOL- id", sum(1 for r in late_tasks if r["task"].startswith("TOOL-")), "", f"of {len(late_tasks)}")
    for name, test in (("all models", lambda m: True), ("Anthropic models", lambda m: m.startswith("claude")), ("Moonshot models", lambda m: m.startswith("moonshot"))):
        v = [num(r, "peak_context") for r in study if test(r["model"]) and num(r, "peak_context") is not None]
        emit(f"median peak context per session: {name}", f"{st.median(v) / 1000:.1f}", "K tokens", f"n = {len(v)}")
    for name, test in (("Anthropic models", lambda m: m.startswith("claude")), ("Moonshot models", lambda m: m.startswith("moonshot"))):
        rs = [r for r in study if test(r["model"])]
        emit(f"tokens, {name}", "; ".join(f"{k} {sum(num(r, k) or 0 for r in rs) / 1e6:.2f} M" for k in ("tokens_input", "tokens_output", "cache_read", "cache_write")), "",
             f"n = {len(rs)} sessions; estimated pay-as-you-go cost {sum(num(r, 'cost_est') or 0 for r in rs):.0f} USD")
    emit("subagents", "; ".join(f"{k} {sum(num(r, k) or 0 for r in study) / 1e6:.2f} M" for k in ("sub_tokens_in", "sub_tokens_out", "sub_cache_read")), "",
         f"{sum(1 for r in study if (num(r, 'subagents') or 0) > 0)} sessions used subagents; estimated cost {sum(num(r, 'sub_cost_est') or 0 for r in study):.2f} USD; not in the per-session totals")

    # ------------------------------------------------------ added 16 Dec 2026
    emit("corpus rows by origin", "; ".join(f"{k} {v}" for k, v in Counter(r["origin"] for r in study).most_common()), "",
         "recorded = at the study-end commit; recovered = derived in December, see analysis/missing-sessions")
    emit("time splits filled in", sum(1 for r in study if r["split_source"] == "recovered"), "", "sessions of 13 Aug, cut where the stored row was cut")
    k3 = sorted((r for r in before if r["model"] == "moonshotai/Kimi-K3"), key=wait, reverse=True)
    emit("Kimi K3 before the rule: longest wait", f"{wait(k3[0]) / 3600:.2f}", "h", f"of {sum(map(wait, k3)) / 3600:.2f} h in {len(k3)} sessions; started {k3[0]['started']}")
    emit("Kimi K3 before the rule, without that session: waiting", pct(sum(map(wait, k3[1:])), wall(k3[1:])), "% of wall", f"n = {len(k3) - 1}")
    late_set = late_rows()
    emit("check: sessions without a row, from 12 Aug", len(late_set), "", f"wall {wall(late_set) / 3600:.1f} h; waiting {sum(map(wait, late_set)) / 3600:.1f} h; idle {sum(map(idle, late_set)) / 3600:.1f} h; {model_mix(late_set)}; started {min(r['started'] for r in late_set)[:10]} to {max(r['started'] for r in late_set)[:10]}")
    full = study + late_set
    emit("check: with them, sessions", len(full), "", f"wall {wall(full) / 3600:.1f} h; waiting {sum(map(wait, full)) / 3600:.1f} h = {pct(sum(map(wait, full)), wall(full))}%")
    fb = [r for r in full if known(r) and when(r["started"]) < RULE]
    fa = [r for r in full if known(r) and when(r["started"]) >= RULE]
    for label, key in (("waiting", wait), ("idle", idle), ("waiting plus idle", lambda r: wait(r) + idle(r))):
        emit(f"check: with them, {label} before -> after the rule", f"{pct(sum(map(key, fb)), wall(fb))} -> {pct(sum(map(key, fa)), wall(fa))}", "% of wall", f"n = {len(fb)} -> {len(fa)}")
        for model, name in MODELS.items():
            b, a = [r for r in fb if r["model"] == model], [r for r in fa if r["model"] == model]
            emit(f"check: with them, {label} before -> after: {name}", f"{pct(sum(map(key, b)), wall(b))} -> {pct(sum(map(key, a)), wall(a))}", "% of wall", f"n = {len(b)} -> {len(a)}")
    top = sorted(fa, key=idle, reverse=True)[:2]
    emit("check: with them, idle after the rule", f"{sum(map(idle, fa)) / 3600:.1f}", "h", "the two longest: " + "; ".join(f"{r['started'][5:16]} {idle(r) / 3600:.1f} h" for r in top))

    OUTPUT.parent.mkdir(exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter="\t", lineterminator="\n")
        writer.writerow(["metric", "value", "unit", "basis"])
        writer.writerows(OUT)
    print(f"wrote {OUTPUT} ({len(OUT)} rows)")


if __name__ == "__main__":
    if not SOURCE.exists():
        sys.exit(f"{SOURCE} not found")
    main()
