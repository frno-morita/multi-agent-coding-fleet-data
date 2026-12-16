"""A4-review: apply an agent-independent mesh check to every OBJ the script
fuzz exported. Per solid object (`Generic`/`Wall` names, i.e. Box and Wall
output): every undirected edge used exactly twice, once per direction
(closed + consistently oriented), and signed divergence-theorem volume > 0.
Curves export no faces and are skipped. Stdlib only; python3 -I.
usage: obj_sweep.py <dir>
"""
import collections
import glob
import os
import sys


def objects(path):
    verts, objs, cur = [], [], None
    for raw in open(path, encoding="utf-8"):
        t = raw.split()
        if not t:
            continue
        if t[0] == "o":
            cur = {"name": t[1] if len(t) > 1 else "?", "faces": []}
            objs.append(cur)
        elif t[0] == "v":
            verts.append(tuple(float(x) for x in t[1:4]))
        elif t[0] == "f":
            idx = [int(p.split("/")[0]) for p in t[1:]]
            cur["faces"].append([i - 1 if i > 0 else len(verts) + i for i in idx])
    return verts, objs


tally = collections.Counter()
bad = []
for path in sorted(glob.glob(os.path.join(sys.argv[1], "case-*.obj"))):
    verts, objs = objects(path)
    for o in objs:
        if not o["faces"]:
            tally["no-faces"] += 1
            continue
        weld, tris = {}, []
        for f in o["faces"]:
            ids = [weld.setdefault(tuple(round(c, 9) for c in verts[i]), len(weld)) for i in f]
            tris += [(ids[0], ids[k], ids[k + 1]) for k in range(1, len(ids) - 1)]
        pos = [None] * len(weld)
        for p, i in weld.items():
            pos[i] = p
        d = collections.Counter()
        for a, b, c in tris:
            for u, v in ((a, b), (b, c), (c, a)):
                d[(u, v)] += 1
        closed = all(n == 1 and d.get((v, u), 0) == 1 for (u, v), n in d.items())
        vol = sum(
            (pos[a][0] * (pos[b][1] * pos[c][2] - pos[c][1] * pos[b][2])
             - pos[a][1] * (pos[b][0] * pos[c][2] - pos[c][0] * pos[b][2])
             + pos[a][2] * (pos[b][0] * pos[c][1] - pos[c][0] * pos[b][1])) / 6.0
            for a, b, c in tris)
        ok = closed and vol > 0
        tally[("solid-ok" if ok else "solid-BAD")] += 1
        if not ok:
            bad.append((os.path.basename(path), o["name"], closed, vol))
print(dict(tally))
for b in bad[:20]:
    print("BAD", b)
