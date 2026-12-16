"""Summarise ci-jobs.tsv (run_id, sha8, started_at, job name, conclusion,
failing steps) into per-job counts and a per-day strip. Stdlib only."""
import collections
import sys

rows = [l.rstrip('\n').split('\t') for l in open(sys.argv[1])]
short = {
    'Rust core — test, clippy, fmt, wasm32': 'core',
    'Supply chain — hardening is in force': 'supply',
    'Svelte chrome — typecheck': 'web',
    'Coordination scripts — shellcheck and selftest': 'scripts',
    'Rust perf baseline (advisory)': 'perf',
}
runs = collections.OrderedDict()
for rid, sha, started, name, concl, failstep in rows:
    runs.setdefault((rid, sha), {})[short.get(name, name)] = (concl, failstep, started)
print('runs:', len(runs))
per_job = collections.defaultdict(collections.Counter)
for js in runs.values():
    for j, (c, f, _) in js.items():
        per_job[j][c + (':' + f if f else '')] += 1
for j in ('core', 'supply', 'web', 'scripts', 'perf'):
    print(j, dict(per_job[j]))
print()
print('day        runs core scripts perf web supply  (G=success R=failure C=cancelled S=skipped -=absent)')
code = {'success': 'G', 'failure': 'R', 'cancelled': 'C', 'skipped': 'S'}
byday = collections.OrderedDict()
for (rid, sha), js in sorted(runs.items(), key=lambda kv: min(v[2] for v in kv[1].values())):
    day = min(v[2] for v in js.values())[:10]
    byday.setdefault(day, []).append(js)
for day, lst in byday.items():
    def strip(j):
        return ''.join(code.get(js.get(j, ('-',))[0], '-') for js in lst)
    print(day, '%4d' % len(lst), strip('core'), strip('scripts'), strip('perf'), strip('web'), strip('supply'))
