"""A4 probe: board state at the study-end tag, from files only.

Reads (never writes) <root>/.aurora/tasks.d/*.tsv (one row per task:
id, deps, files, title) and <root>/.aurora/done/<id> (key: value lines).
A row is DONE if a done record exists; otherwise OPEN, and OPEN rows are
AVAILABLE when every dependency is done, else BLOCKED. (Claims are not
modelled; task.sh's own 'status' is the authority.) Also counts done records
carrying 'forced: yes' (landed with a gate leg overridden).
Optional argv[2..]: task ids to print with their status.
Stdlib only; run with python3 -I.
"""
import os
import sys
from collections import Counter

root = sys.argv[1]
tasks_dir = os.path.join(root, ".aurora/tasks.d")
done_dir = os.path.join(root, ".aurora/done")
rows = {}
for name in os.listdir(tasks_dir):
    if not name.endswith(".tsv"):
        continue
    with open(os.path.join(tasks_dir, name), encoding="utf-8") as fh:
        line = fh.readline().rstrip("\n")
    parts = line.split("\t")
    tid = parts[0]
    deps = [d for d in (parts[1].split(",") if len(parts) > 1 else []) if d and d != "-"]
    title = parts[3] if len(parts) > 3 else ""
    rows[tid] = (deps, title)
done = {}
for name in os.listdir(done_dir):
    path = os.path.join(done_dir, name)
    if os.path.isfile(path):
        kv = {}
        with open(path, encoding="utf-8") as fh:
            for ln in fh:
                if ": " in ln:
                    k, v = ln.rstrip("\n").split(": ", 1)
                    kv[k] = v
        done[name] = kv
status = {}
for tid, (deps, _) in rows.items():
    if tid in done:
        status[tid] = "done"
    elif all(d in done for d in deps):
        status[tid] = "available"
    else:
        status[tid] = "blocked"
c = Counter(status.values())
print(f"rows in tasks.d: {len(rows)}")
print(f"done records: {len(done)} (done records without a tasks.d row: {len(set(done) - set(rows))})")
print("status: " + ", ".join(f"{k}={v}" for k, v in sorted(c.items())))
forced = [t for t, kv in done.items() if kv.get("forced") == "yes"]
print(f"done records with 'forced: yes': {len(forced)}")
fin = sorted(kv.get("finished", "") for kv in done.values() if kv.get("finished"))
print(f"finished range: {fin[0] if fin else '-'} .. {fin[-1] if fin else '-'}")
for tid in sys.argv[2:]:
    deps, title = rows.get(tid, ([], "(no tasks.d row)"))
    print(f"{tid}\t{status.get(tid, '?')}\tforced={done.get(tid, {}).get('forced', '-')}\t{title[:150]}")
