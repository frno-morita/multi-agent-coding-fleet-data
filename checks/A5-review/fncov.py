"""Re-derive kernel function coverage merging duplicate crate copies (stdlib only).
Usage: python3 -I fncov.py <kernel.lcov> <crate-src-root> <scout cov_prod.py dir>"""
import sys, os, re, collections
LCOV, ROOT, HDIR = sys.argv[1:4]
ROOT = os.path.realpath(ROOT)
# reuse the scout's mask function (text before the lcov parse loop)
src = open(os.path.join(HDIR, "cov_prod.py")).read()
head = src.split("recs, cur = {}, None")[0].replace("LCOV, ROOT, OUT = sys.argv[1:4]", "")
ns = {"__name__": "x", "ROOT": ROOT}
exec(head, ns)
test_mask = ns["test_mask"]
recs, cur = {}, None
for ln in open(LCOV):
    ln = ln.rstrip("\n")
    if ln.startswith("SF:"):
        cur = os.path.realpath(ln[3:]); recs.setdefault(cur, {"fn": {}, "fnda": collections.Counter()})
    elif ln.startswith("FN:") and cur:
        a, n = ln[3:].split(",", 1); recs[cur]["fn"][n] = int(a)
    elif ln.startswith("FNDA:") and cur:
        a, n = ln[5:].split(",", 1); recs[cur]["fnda"][n] += int(a)
masks, tfiles = {}, set()
for d, _, names in os.walk(ROOT):
    for nm in names:
        if nm.endswith(".rs"):
            p = os.path.realpath(os.path.join(d, nm)); masks[p], tf = test_mask(p); tfiles |= tf
byname = [0, 0]; byline = [0, 0]; strip = [0, 0]
for p, r in recs.items():
    if not p.startswith(ROOT + "/") or p in tfiles:
        continue
    m = masks.get(p, set())
    fns = {n: l for n, l in r["fn"].items() if l not in m}
    byname[0] += len(fns); byname[1] += sum(1 for n in fns if r["fnda"][n] > 0)
    g = collections.defaultdict(int)
    for n in fns:
        g[re.sub(r"Cs[0-9A-Za-z_]+_6aurora", "C_6aurora", n)] += r["fnda"][n]
    strip[0] += len(g); strip[1] += sum(1 for v in g.values() if v > 0)
    gl = collections.defaultdict(int)
    for n, l in fns.items():
        gl[l] += r["fnda"][n]
    byline[0] += len(gl); byline[1] += sum(1 for v in gl.values() if v > 0)
for k, v in (("by mangled name (scout method)", byname), ("crate hash stripped", strip), ("by start line", byline)):
    print(f"{k}: {v[1]}/{v[0]} = {100*v[1]/v[0]:.2f}%")
