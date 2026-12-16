#!/bin/bash
# Per-test execution times for the kernel unit-test binary, via libtest's
# unstable --report-time (RUSTC_BOOTSTRAP=1 unlocks -Z on a stable-built
# test harness at runtime). Same prebuilt binary; no recompilation.
S=/work
O=$S/probes/A1
BIN=$S/target/debug/deps/aurora-afdd659db7137c9a
cd "$S/study-end/crate" || exit 9
echo "## uptime before: $(uptime)" > "$O/report_time.meta"
RUSTC_BOOTSTRAP=1 "$BIN" -Z unstable-options --format json --report-time > "$O/report_time.jsonl" 2> "$O/report_time.err"
echo "## exit $?" >> "$O/report_time.meta"
echo "## uptime after: $(uptime)" >> "$O/report_time.meta"
python3 -I - "$O/report_time.jsonl" <<'PY' > "$O/report_time.summary"
import json, sys
rows = []
suite = None
for line in open(sys.argv[1]):
    line = line.strip()
    if not line.startswith('{'):
        continue
    d = json.loads(line)
    if d.get('type') == 'test' and d.get('event') in ('ok', 'failed'):
        rows.append((d.get('exec_time', 0.0), d['name'], d['event']))
    if d.get('type') == 'suite' and d.get('event') in ('ok', 'failed'):
        suite = d
rows.sort(reverse=True)
tot = sum(r[0] for r in rows)
print('tests timed:', len(rows), ' sum of per-test exec_time s: %.1f' % tot)
print('suite:', suite)
for thr in (0.1, 1, 5, 10):
    print('tests >= %gs: %d' % (thr, sum(1 for r in rows if r[0] >= thr)))
print('top 15:')
for t, n, e in rows[:15]:
    print('%8.2f  %s  %s' % (t, e, n))
PY
