#!/usr/bin/env python3
"""Reviewer probe (independent of the scout's check_mesh.py): position-sensitive
check of exported STL walls against an analytic CSG predicate.

For each sweep case: sample points in the wall's local bounding box (expanded),
map them to world coordinates with the transform the driver applied
(rotation about Z by rot degrees, then translation), and compare
  analytic: inside box [0,L]x[0,T]x[0,H] and not inside any opening box
  mesh:     ray-cast parity against the exported STL triangles
Points within EPS of an analytic boundary are skipped (f32 + tolerance band).
Also: independent divergence-theorem volume of the STL vs closed form.

Usage: python3 -I membership.py <out-dir-with-sweep_params.txt-and-sweep/> [n_points] [max_cases]
Stdlib only.
"""
import math
import random
import struct
import sys

EPS = 2e-3


def read_stl(path):
    data = open(path, "rb").read()
    if data[:5] == b"solid" and b"facet" in data[:400]:
        tris, cur = [], []
        for line in data.decode().splitlines():
            t = line.split()
            if t and t[0] == "vertex":
                cur.append(tuple(float(v) for v in t[1:4]))
                if len(cur) == 3:
                    tris.append(tuple(cur))
                    cur = []
        return tris
    n = struct.unpack_from("<I", data, 80)[0]
    tris = []
    off = 84
    for _ in range(n):
        v = struct.unpack_from("<12f", data, off)
        tris.append((v[3:6], v[6:9], v[9:12]))
        off += 50
    return tris


def volume(tris):
    s = 0.0
    for a, b, c in tris:
        s += (a[0] * (b[1] * c[2] - b[2] * c[1])
              - a[1] * (b[0] * c[2] - b[2] * c[0])
              + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return s / 6.0


def ray_parity(p, tris, d):
    # Moller-Trumbore, count hits with t > 0
    cnt = 0
    for a, b, c in tris:
        e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        h = (d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0])
        det = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2]
        if abs(det) < 1e-14:
            continue
        inv = 1.0 / det
        s = (p[0] - a[0], p[1] - a[1], p[2] - a[2])
        u = inv * (s[0] * h[0] + s[1] * h[1] + s[2] * h[2])
        if u < 0.0 or u > 1.0:
            continue
        q = (s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0])
        v = inv * (d[0] * q[0] + d[1] * q[1] + d[2] * q[2])
        if v < 0.0 or u + v > 1.0:
            continue
        t = inv * (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2])
        if t > 1e-9:
            cnt += 1
    return cnt % 2 == 1


def parse(line):
    f = line.split()
    L, T, H, rot, tx, ty = (float(x) for x in f[1:7])
    n = int(f[7])
    boxes = []  # opening boxes in local coords: (x0, x1, z0, z1); y spans through
    k = 8
    for _ in range(n):
        x0, w, sill, h = (float(x) for x in f[k:k + 4])
        boxes.append((x0, x0 + w, sill, sill + h))
        k += 4
    if f[k] != "-":
        x0, w, dh = (float(x) for x in f[k:k + 3])
        boxes.append((x0, x0 + w, -1.0, dh))  # door: stands on (and through) the base
    return f[0], L, T, H, rot, tx, ty, boxes


def analytic(q, L, T, H, boxes):
    x, y, z = q
    # distance to the nearest analytic boundary plane (only planes that bound the solid)
    planes = [abs(x), abs(x - L), abs(y), abs(y - T), abs(z), abs(z - H)]
    for x0, x1, z0, z1 in boxes:
        planes += [abs(x - x0), abs(x - x1), abs(z - z0), abs(z - z1)]
    if min(planes) < EPS:
        return None
    inside = 0 < x < L and 0 < y < T and 0 < z < H
    if inside:
        for x0, x1, z0, z1 in boxes:
            if x0 < x < x1 and z0 < z < z1:
                return False
    return inside


def main():
    out = sys.argv[1]
    npts = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    maxc = int(sys.argv[3]) if len(sys.argv) > 3 else 10**9
    # Sensitivity control: shift every analytic opening along the wall by DX metres.
    # A correct oracle must then report mismatches.
    shift = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
    rng = random.Random(20261202)
    d = (0.5773, 0.5779, 0.5767)  # generic ray direction
    nd = math.sqrt(sum(c * c for c in d))
    d = tuple(c / nd for c in d)
    cases = mism = tested = 0
    worst_vol = 0.0
    bad = []
    for line in open(f"{out}/sweep_params.txt"):
        if cases >= maxc:
            break
        cid, L, T, H, rot, tx, ty, boxes = parse(line)
        boxes = [(x0 + shift, x1 + shift, z0, z1) for x0, x1, z0, z1 in boxes]
        tris = read_stl(f"{out}/sweep/{cid}.stl")
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        vcl = L * T * H - sum((x1 - x0) * (z1 - max(z0, 0.0)) * T for x0, x1, z0, z1 in boxes)
        worst_vol = max(worst_vol, abs(volume(tris) - vcl) / vcl)
        m = 0
        for _ in range(npts):
            # bias half the points into the opening regions
            if boxes and rng.random() < 0.5:
                x0, x1, z0, z1 = rng.choice(boxes)
                q = (rng.uniform(x0 - 0.2, x1 + 0.2), rng.uniform(-0.05, T + 0.05), rng.uniform(max(z0, 0) - 0.2, z1 + 0.2))
            else:
                q = (rng.uniform(-0.2, L + 0.2), rng.uniform(-0.05, T + 0.05), rng.uniform(-0.2, H + 0.2))
            a = analytic(q, L, T, H, boxes)
            if a is None:
                continue
            p = (c * q[0] - s * q[1] + tx, s * q[0] + c * q[1] + ty, q[2])
            tested += 1
            if ray_parity(p, tris, d) != a:
                m += 1
        mism += m
        cases += 1
        if m:
            bad.append((cid, m))
    print(f"cases {cases}  points tested {tested}  mismatches {mism}  max |V_stl-V_closed|/V {worst_vol:.1e}")
    for cid, m in bad[:20]:
        print(f"MISMATCH case {cid}: {m} points")
    sys.exit(1 if mism else 0)


if __name__ == "__main__":
    main()
