#!/usr/bin/env python3
"""The gate and landing events of the trial that survive, as a table.

The coordination script wrote one ref per gate run and per landing attempt to the
board (PLAN.md D77), under refs/aurora/stats/done/ and refs/aurora/stats/land/.
The trial ran on two machines in turn, each with a board of its own, and only
commits crossed between them. Most of these events are lost:

    Linux machine   its board was created anew on 13 September 2026 and holds no
                    event from before that day
    Mac             its board begins on 16 August 2026

This script reads the Mac's board, keeps the events up to the study-end commit, and
writes analysis/recount/board-events.tsv, one row per event. That table is the
record: the board exists on one machine, so the script is not part of run_all.sh.

    python3 scripts/recount/board_events.py --board ../aurora.git

Only numbers, task ids and fixed words are kept. The name of the session, its
owner, and the text of a failed check are left out. The summary that the script
prints is what the manuscript quotes. Python 3.9 standard library only.

Columns
-------
at            time of the event (UTC)
kind          done: a run of the gate; land: an attempt to land
task          task id
result        done: green, red, forced
              land: landed, conflict (the rebase stopped), regate-red (the rebase
              succeeded and the second run of the gate failed), aborted
flow          workspace (a worktree of its own) or primary (the main checkout)
leg           done: the check that failed, or "-"
races         land: pushes lost to another session
regate_secs   land: seconds in the second run of the gate; 0 when the mainline had
              not moved, so that no second run was needed
secs          seconds in all
"""

import argparse
import csv
import statistics
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "analysis" / "recount" / "board-events.tsv"
STUDY_END = "2026-08-19T21:11:35Z"  # e0324546
COLS = ["at", "kind", "task", "result", "flow", "leg", "races", "regate_secs", "secs"]


def git(board, *args):
    return subprocess.run(["git", "-C", board, *args], capture_output=True, text=True, check=True).stdout


def read(board):
    rows = []
    for kind in ("done", "land"):
        for oid in git(board, "for-each-ref", "--format=%(objectname)", f"refs/aurora/stats/{kind}").split():
            body = dict(line.split(": ", 1) for line in git(board, "cat-file", "-p", oid).splitlines() if ": " in line)
            assert body["kind"] == kind, oid
            if body["at"] <= STUDY_END:
                rows.append({c: body.get(c, "-") for c in COLS})
    return sorted(rows, key=lambda r: (r["at"], r["kind"], r["task"]))


def secs(rows, col="secs"):
    v = sorted(int(r[col]) for r in rows)
    return f"n {len(v)}, median {statistics.median(v):g}, min {v[0]}, max {v[-1]}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--board", required=True, help="the bare repository that serves as the board")
    rows = read(ap.parse_args().board)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    done, land = ([r for r in rows if r["kind"] == k] for k in ("done", "land"))
    print(f"{len(rows)} events, {rows[0]['at']} to {rows[-1]['at']}")
    for name, x in (("gate runs", done), ("landing attempts", land)):
        print(f"{name}: {len(x)} of {len({r['task'] for r in x})} tasks; by day",
              dict(Counter(r["at"][:10] for r in x)), "; result", dict(Counter(r["result"] for r in x)))
    print("gate, accepted runs, seconds:", secs([r for r in done if r["result"] == "green"]))
    print("gate, refused runs, seconds:", secs([r for r in done if r["result"] == "red"]))
    print("refused by check:", dict(Counter(r["leg"] for r in done if r["result"] == "red")))
    print("landing: races lost", sum(int(r["races"]) for r in land),
          "; second gate runs, seconds:", secs([r for r in land if int(r["regate_secs"])], "regate_secs"))
    print("landing: tasks that met a conflict", sorted({r["task"] for r in land if r["result"] == "conflict"}),
          "; landed afterwards", sorted({r["task"] for r in land if r["result"] == "landed"}
                                        & {r["task"] for r in land if r["result"] in ("conflict", "regate-red")}))


main()
