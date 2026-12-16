#!/usr/bin/env python3
"""Time split of corpus sessions that were stored without one, up to the moment their row was cut.

    python analysis/missing-sessions/split_at_cut.py <study clone at e0324546> <opencode.db> <out.tsv>

`collect.sh` derives a row up to the session's last event. A row of the corpus was cut while its session
was finishing, so this script applies the collector's definitions (scripts/agent_stats.sh, collect_one) to
the same database with every record cut at the stored end of the session. Wall time then equals the stored
value. The same method is applied to the sessions that do have a stored split, as a check, and the largest
difference is printed. Reads the database read-only; only numbers and ids leave it.
"""
import collections
import csv
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ["wall_s", "llm_active_s", "tool_s", "tool_question_s", "stall_s", "stall_n", "idle_s"]


def union(windows):
    total, covered = 0, None
    for start, end in sorted(windows):
        if covered is None or start >= covered:
            total += end - start
        elif end > covered:
            total += end - covered
        covered = end if covered is None else max(covered, end)
    return total


def split(db, session, wall_s):
    created = db.execute("SELECT time_created FROM session WHERE id=?", (session,)).fetchone()[0]
    cut = created + wall_s * 1000 + 999  # the stored wall time is in whole seconds
    turns = db.execute(
        "SELECT json_extract(data,'$.time.created'), COALESCE(json_extract(data,'$.time.completed'), time_updated)"
        " FROM message WHERE session_id=? AND json_extract(data,'$.role')='assistant'", (session,)).fetchall()
    span = sum(min(end, cut) - start for start, end in turns if start < cut)
    parts = db.execute(
        "SELECT message_id, time_created, time_updated, json_extract(data,'$.type'), json_extract(data,'$.tool'),"
        " json_extract(data,'$.time.start'), json_extract(data,'$.time.end')"
        " FROM part WHERE session_id=? AND time_created<?", (session, cut)).fetchall()
    tools = [(p[1], min(p[2], cut)) for p in parts if p[3] == "tool"]
    asked = [(p[1], min(p[2], cut)) for p in parts if p[3] == "tool" and p[4] == "question"]
    by_message = collections.defaultdict(list)
    for p in parts:
        by_message[p[0]].append((p[5] or p[1], min(p[6] or p[2], cut)))
    stall = stalls = 0
    for windows in by_message.values():
        covered = None
        for start, end in sorted(windows):
            if covered is not None and start - covered >= 30000:
                stall, stalls = stall + start - covered, stalls + 1
            covered = end if covered is None else max(covered, end)
    tool = union(tools)
    values = [cut - created, max(0, span - tool - stall), tool, union(asked), stall, None, max(0, cut - created - span)]
    return dict(zip(FIELDS, [stalls if v is None else v // 1000 for v in values]))


def main(repo, database, out):
    db = sqlite3.connect(f"file:{Path(database).expanduser()}?mode=ro", uri=True)
    here = {row[0] for row in db.execute("SELECT id FROM session WHERE parent_id IS NULL")}
    found, checked, worst = [], 0, 0
    for path in sorted((Path(repo) / ".aurora" / "stats.d").glob("ses_*.tsv")):
        row = dict(line.split("\t", 1) for line in path.read_text(encoding="utf-8").splitlines() if "\t" in line)
        if row["session"] not in here:
            continue
        derived = split(db, row["session"], int(row["wall_s"]))
        if row["tool_question_s"] == "-":
            found.append({"session": row["session"], **derived})
        else:
            checked += 1
            worst = max([worst, *(abs(derived[f] - int(row[f])) for f in FIELDS if row.get(f, "-") != "-")])
    with open(out, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, ["session", *FIELDS], delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(found)
    stamp = datetime.now(timezone.utc).date()
    print(f"{stamp}: {len(found)} splits written; {checked} stored splits reproduced, largest difference {worst} s")


if __name__ == "__main__":
    main(*sys.argv[1:])
