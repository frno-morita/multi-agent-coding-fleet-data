"""A4 probe: an oracle the agents did not write, over an exported OBJ.

Per `o` object: weld vertex positions (exact after rounding to 1e-9 m),
fan-triangulate faces, then report
  - triangle count, welded vertex count, axis-aligned bbox
  - closed & consistently oriented: every undirected edge used exactly twice,
    once in each direction
  - signed volume by the divergence theorem (sum of signed tetrahedra to origin)
  - Euler characteristic V - E + F over the welded triangle mesh
Input: path to an .obj written by `aurora-service convert --to obj`.
Stdlib only; run with python3 -I.
"""
import sys
from collections import Counter

objs = []
cur = None
verts = []  # global, OBJ indices are file-global
for raw in open(sys.argv[1], encoding="utf-8"):
    parts = raw.split()
    if not parts:
        continue
    if parts[0] == "o":
        cur = {"name": parts[1] if len(parts) > 1 else "?", "faces": []}
        objs.append(cur)
    elif parts[0] == "v":
        verts.append(tuple(float(x) for x in parts[1:4]))
    elif parts[0] == "f":
        idx = [int(p.split("/")[0]) for p in parts[1:]]
        idx = [i - 1 if i > 0 else len(verts) + i for i in idx]
        cur["faces"].append(idx)

def key(p):
    return tuple(round(c, 9) for c in p)

print("object\ttris\tV\tE\tF\tV-E+F\tclosed_oriented\tvolume_m3\tbbox_min\tbbox_max")
total = 0.0
for o in objs:
    weld = {}
    tris = []
    for f in o["faces"]:
        ids = [weld.setdefault(key(verts[i]), len(weld)) for i in f]
        for k in range(1, len(ids) - 1):
            tris.append((ids[0], ids[k], ids[k + 1]))
    pos = [None] * len(weld)
    for p, i in weld.items():
        pos[i] = p
    directed = Counter()
    for a, b, c in tris:
        for u, v in ((a, b), (b, c), (c, a)):
            directed[(u, v)] += 1
    undirected = Counter()
    for (u, v), n in directed.items():
        undirected[frozenset((u, v))] += n
    closed = all(n == 2 for n in undirected.values()) and all(
        directed[(u, v)] == 1 and directed[(v, u)] == 1 for (u, v) in directed
    )
    vol = 0.0
    for a, b, c in tris:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = pos[a], pos[b], pos[c]
        vol += (x1 * (y2 * z3 - y3 * z2) - y1 * (x2 * z3 - x3 * z2) + z1 * (x2 * y3 - x3 * y2)) / 6.0
    total += vol
    xs, ys, zs = zip(*pos)
    V, E, F = len(pos), len(undirected), len(tris)
    print(f"{o['name']}\t{F}\t{V}\t{E}\t{F}\t{V - E + F}\t{closed}\t{vol:.9f}\t"
          f"({min(xs):g},{min(ys):g},{min(zs):g})\t({max(xs):g},{max(ys):g},{max(zs):g})")
print(f"TOTAL volume {total:.9f} m3 over {len(objs)} object(s)")
