#!/usr/bin/env python3
"""A2 authors-written geometry oracle (Python 3 stdlib only; run with python3 -I).

Reads what the study-end kernel EXPORTED (binary STL per element, one OBJ for the
document) plus the kernel's own numbers (kernel.tsv, sections.tsv, contours.tsv)
written by the Rust driver, and compares three independent sources:

  closed  -- closed-form value stated here by the authors (never by an agent)
  kernel  -- the kernel's own measurement (solid_volume / quantities.rs)
  mesh    -- measured here from the exported triangles (divergence theorem)

Mesh checks (independent of validate.rs): every undirected edge used by exactly
two triangles; every directed edge used once and its reverse once (consistent
orientation); per connected component V - E + F and genus; signed volume > 0
(outward normals); stored facet normals agree with the winding.

Usage: python3 -I check_mesh.py <out-dir>
"""
import math
import struct
import sys
from collections import defaultdict

OUT = sys.argv[1]
F32_EPS = 2.0 ** -24    # STL/OBJ carry f32 coordinates: half an ulp, relative
TOL_EXACT = 1e-9        # kernel is f64 on exact inputs

# ----------------------------------------------------------------- inputs
# These replicate the DRIVER'S INPUTS (shapes the authors chose). The expected
# values below are derived here and nowhere else.

def ngon(n, r, cx, cy):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]

def star(k2, r_out, r_in, cx, cy):
    return [(cx + (r_out if k % 2 == 0 else r_in) * math.cos(2 * math.pi * k / k2),
             cy + (r_out if k % 2 == 0 else r_in) * math.sin(2 * math.pi * k / k2)) for k in range(k2)]

def shoelace(p):
    return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))

def perim(p):
    return sum(math.dist(p[i], p[(i + 1) % len(p)]) for i in range(len(p)))

def prism(poly, h):
    a = abs(shoelace(poly))
    return {"volume": a * h, "area": 2 * a + perim(poly) * h}

LPLAN = [(20, 0), (26, 0), (26, 2), (22, 2), (22, 5), (20, 5)]

def wall(L, T, H, windows=(), doors=()):
    """Closed forms for a straight wall LxTxH with through-openings (w, h)
    strictly inside the facade (windows) or standing on the base (doors).
    IFC4 Qto_WallBaseQuantities definitions (buildingSMART):
      GrossSideArea = elevation area of the wall's middle plane, openings ignored
      NetSideArea   = the same, openings subtracted."""
    holes = sum(w * h for w, h in windows) + sum(w * h for w, h in doors)
    gross = L * H
    return {
        "volume": L * T * H - T * holes,
        "genus": len(windows),           # a through-window is a handle; a door is a notch
        "GrossSideArea": gross,
        "NetSideArea": gross - holes,
        "plan_shadow": L * T,             # XY projection of the solid
        "base_contact": (L - sum(w for w, _ in doors)) * T,
        "area": 2 * (L * H - holes) + 2 * L * T - T * sum(w for w, _ in doors) + 2 * T * H
                + sum(2 * (w + h) * T for w, h in windows) + sum((2 * h + w) * T for w, h in doors),
    }

# Terrain surfaces (the same formulas the driver samples).
SURF = {
    "plane": lambda x, y: 1 + 0.1 * x + 0.2 * y,
    "hypar": lambda x, y: 0.05 * x * y,
    "parab": lambda x, y: 0.02 * ((x - 5) ** 2 + (y - 5) ** 2) + 0.01 * (x - 5) * (y - 5),
}
GRID = {"plane": (11, 1.0), "hypar": (11, 1.0), "parab": (21, 0.5)}
BASE = -1.0

def terrain_truths(kind):
    f = SURF[kind]
    n, d = GRID[kind]
    z = lambda i, j: f(i * d, j * d)
    bil = tri_sw = tri_se = 0.0
    for j in range(n - 1):
        for i in range(n - 1):
            a, b, c, e = z(i, j), z(i + 1, j), z(i, j + 1), z(i + 1, j + 1)
            A = d * d
            bil += A * (a + b + c + e) / 4                          # exact bilinear-patch integral
            tri_sw += A / 6 * (2 * a + b + 2 * e + c)               # split on (i,j)-(i+1,j+1)
            tri_se += A / 6 * (a + 2 * b + 2 * c + e)               # split on (i+1,j)-(i,j+1)
    ext = ((n - 1) * d) ** 2
    analytic = {  # integral of the continuous surface over [0,10]^2
        "plane": 100 * (1 + 0.1 * 5 + 0.2 * 5),
        "hypar": 0.05 * 50 * 50,
        "parab": 0.02 * 2 * 10 * (250 / 3),
    }[kind]
    off = -BASE * ext
    return {"analytic": analytic + off, "bilinear": bil + off, "tri_sw_ne": tri_sw + off, "tri_se_nw": tri_se + off}

CLOSED = {
    "box_4x3x2.5": {"volume": 30.0, "area": 59.0, "genus": 0},
    "lplan_prism": dict(prism(LPLAN, 3.0), genus=0),
    "ngon32_prism": dict(prism(ngon(32, 1.5, 40, 10), 2.0), genus=0),
    "star7_prism": dict(prism(star(14, 2.0, 1.0, 60, 10), 1.7), genus=0),
    "far_box_at_5km": {"volume": 1.0, "area": 6.0, "genus": 0},
    "wall_plain": wall(6, 0.3, 3),
    "wall_door": wall(6, 0.3, 3, doors=[(1.0, 2.0)]),
    "wall_multi": wall(10, 0.2, 3, windows=[(1.2, 1.0), (1.2, 1.0)], doors=[(0.9, 2.1)]),
    "xf_wall_rot": wall(10, 0.2, 3, windows=[(1.2, 1.0), (1.2, 1.0)]),
    "neg_overlap_wall": wall(6, 0.3, 3, windows=[(1.2, 1.0)]),
    "xf_rotate37_translate": {"volume": 30.0, "area": 59.0, "genus": 0},
    "xf_scale_2_0.5_3": {"volume": 90.0, "area": 2 * (8 * 1.5 + 8 * 7.5 + 1.5 * 7.5), "genus": 0},
}
for k in ("plane", "hypar", "parab"):
    t = terrain_truths(k)
    CLOSED["terrain_" + k] = {"volume": t["bilinear"], "genus": 0, **{"vol_" + a: b for a, b in t.items()}}

SECTION_CLOSED = {
    "section_box_z1.25": (12.0, 1),
    "section_box_x2": (7.5, 1),
    "section_wall_door_z1.0": (6 * 0.3 - 1.0 * 0.3, 2),
    "section_wall_door_z2.5": (6 * 0.3, 1),
    "section_wall_multi_z1.5": (10 * 0.2 - 0.2 * (1.2 + 1.2 + 0.9), 4),
    "section_wall_multi_elev": (30 - (1.2 + 1.2 + 0.9 * 2.1), None),
}

# ----------------------------------------------------------------- readers
def read_kernel():
    k = defaultdict(dict)
    for line in open(f"{OUT}/kernel.tsv"):
        case, metric, value = line.rstrip("\n").split("\t", 2)
        k[case][metric] = value
    return k

def read_stl(path):
    data = open(path, "rb").read()
    assert not data[:5] == b"solid", "binary STL must not start with 'solid'"
    (n,) = struct.unpack_from("<I", data, 80)
    assert len(data) == 84 + 50 * n, f"size {len(data)} != 84+50*{n}"
    tris = []
    for t in range(n):
        vals = struct.unpack_from("<12fH", data, 84 + 50 * t)
        tris.append((vals[0:3], vals[3:6], vals[6:9], vals[9:12]))
    return tris

def read_obj(path):
    objs, verts, cur = {}, [], None
    for line in open(path):
        if line.startswith("o "):
            cur = line[2:].strip()
            objs[cur] = []
        elif line.startswith("v "):
            verts.append(tuple(float(x) for x in line.split()[1:4]))
        elif line.startswith("f "):
            idx = [int(tok.split("/")[0]) for tok in line.split()[1:]]
            idx = [i - 1 if i > 0 else len(verts) + i for i in idx]
            for a in range(1, len(idx) - 1):       # fan any polygon
                objs[cur].append((None, verts[idx[0]], verts[idx[a]], verts[idx[a + 1]]))
    return objs

# ----------------------------------------------------------------- mesh measures
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def norm(a): return math.sqrt(dot(a, a))

def f32_delta(m):
    """Max vertex displacement from narrowing to f32: half an ulp of the largest
    coordinate per axis, times sqrt(3), times 2 for safety."""
    return 2.0 * math.sqrt(3.0) * m["maxcoord"] * F32_EPS

def f32_bound(m):
    """First-order bound on the volume change: |dV| <= surface area * displacement."""
    return m["area"] * f32_delta(m)

def f32_area_bound(m):
    """First-order bound on the area change: |dA| <= (sum of triangle edge lengths) * displacement."""
    return m["edgelen"] * f32_delta(m)

def measure(tris):
    key = {}
    def vid(p):
        return key.setdefault(tuple(p), len(key))
    faces, degenerate, bad_normals = [], 0, 0
    o = tris[0][1]
    vol = area = edgelen = 0.0
    for nrm, a, b, c in tris:
        ia, ib, ic = vid(a), vid(b), vid(c)
        if len({ia, ib, ic}) < 3:
            degenerate += 1
            continue
        faces.append((ia, ib, ic))
        pa, pb, pc = sub(a, o), sub(b, o), sub(c, o)
        cr = cross(sub(pb, pa), sub(pc, pa))
        vol += dot(pa, cross(pb, pc)) / 6.0
        area += norm(cr) / 2.0
        edgelen += norm(sub(pb, pa)) + norm(sub(pc, pb)) + norm(sub(pa, pc))
        if nrm is not None and norm(cr) > 0 and dot(cr, nrm) / norm(cr) < 0.99:
            bad_normals += 1
    directed = defaultdict(int)
    undirected = defaultdict(list)
    for f, (a, b, c) in enumerate(faces):
        for u, v in ((a, b), (b, c), (c, a)):
            directed[(u, v)] += 1
            undirected[(min(u, v), max(u, v))].append(f)
    nonmanifold = sum(1 for e, fs in undirected.items() if len(fs) != 2)
    misoriented = sum(1 for (u, v), cnt in directed.items() if cnt != 1 or directed.get((v, u), 0) != 1)
    # connected components over shared edges
    parent = list(range(len(faces)))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for fs in undirected.values():
        for f in fs[1:]:
            parent[find(f)] = find(fs[0])
    comps = defaultdict(list)
    for f in range(len(faces)):
        comps[find(f)].append(f)
    comp_stats = []
    for fs in comps.values():
        vs, es = set(), set()
        cvol = 0.0
        for f in fs:
            a, b, c = faces[f]
            vs.update((a, b, c))
            es.update({(min(a, b), max(a, b)), (min(b, c), max(b, c)), (min(c, a), max(c, a))})
        chi = len(vs) - len(es) + len(fs)
        comp_stats.append({"V": len(vs), "E": len(es), "F": len(fs), "chi": chi, "genus": (2 - chi) / 2})
    maxcoord = max(max(abs(c) for c in p) for t in tris for p in t[1:])
    return {
        "maxcoord": maxcoord,
        "triangles": len(tris), "degenerate": degenerate, "nonmanifold_edges": nonmanifold,
        "misoriented_edges": misoriented, "components": len(comps), "comp": comp_stats,
        "volume": vol, "area": area, "edgelen": edgelen, "bad_normals": bad_normals,
    }

# ----------------------------------------------------------------- report
def f(x): return float(x) if x not in (None, "None") else None

def rel(a, b):
    return abs(a - b) / max(abs(b), 1e-300)

def main():
    k = read_kernel()
    fails = 0
    print("# Table A: solids -- closed form vs kernel vs exported STL (authors' checker)")
    print("case\tclosed_V\tkernel_V\tstl_V\tkernel_relerr\tstl_abserr\tf32_bound\tclosed_A\tstl_A\tvalidate.rs\tnonmanifold\tmisoriented\tcomps\tgenus(closed)\tgenus(stl)\tbad_normals\tverdict")
    for case, cl in CLOSED.items():
        kr = k.get(case, {})
        kv = f(kr.get("kernel_solid_volume"))
        stl = f"{OUT}/{case}.stl"
        try:
            m = measure(read_stl(stl))
        except FileNotFoundError:
            print(f"{case}\tNO STL ({kr})")
            fails += 1
            continue
        g_stl = "+".join(str(c["genus"]) for c in m["comp"])
        ok = (kv is not None and rel(kv, cl["volume"]) < TOL_EXACT * 1e3
              and abs(m["volume"] - cl["volume"]) <= f32_bound(m)
              and m["nonmanifold_edges"] == 0 and m["misoriented_edges"] == 0
              and m["volume"] > 0 and m["bad_normals"] == 0 and m["degenerate"] == 0
              and kr.get("kernel_validate_defects") == "0"
              and m["components"] == 1 and m["comp"][0]["genus"] == cl["genus"])
        if "area" in cl:
            ok = ok and abs(m["area"] - cl["area"]) <= f32_area_bound(m)
        fails += not ok
        print(f"{case}\t{cl['volume']:.9g}\t{kv:.12g}\t{m['volume']:.9g}\t{rel(kv, cl['volume']):.1e}\t{abs(m['volume'] - cl['volume']):.1e}\t{f32_bound(m):.1e}\t"
              f"{cl.get('area', float('nan')):.9g}\t{m['area']:.9g}\t{kr.get('kernel_validate_defects')}\t{m['nonmanifold_edges']}\t{m['misoriented_edges']}\t"
              f"{m['components']}\t{cl['genus']}\t{g_stl}\t{m['bad_normals']}\t{'PASS' if ok else 'FAIL'}")

    print("\n# Table B: terrain volume -- which integral does the kernel compute?")
    print("case\tanalytic\tbilinear_exact\ttri_SW-NE\ttri_SE-NW\tkernel\tstl_mesh\tkernel_matches")
    for kind in ("plane", "hypar", "parab"):
        cl = CLOSED["terrain_" + kind]
        kv = f(k["terrain_" + kind]["kernel_solid_volume"])
        mv = measure(read_stl(f"{OUT}/terrain_{kind}.stl"))["volume"]
        cands = {n: cl["vol_" + n] for n in ("analytic", "bilinear", "tri_sw_ne", "tri_se_nw")}
        best = [n for n, v in cands.items() if abs(v - kv) < 1e-9]
        print(f"terrain_{kind}\t{cands['analytic']:.9f}\t{cands['bilinear']:.9f}\t{cands['tri_sw_ne']:.9f}\t{cands['tri_se_nw']:.9f}\t{kv:.9f}\t{mv:.6f}\t{','.join(best) or 'none'}")

    print("\n# Table C: wall quantities (quantities.rs, exported to IFC Qto_WallBaseQuantities) vs IFC4 definitions")
    print("case\tGrossSideArea closed\tkernel\terr%\tNetSideArea closed\tkernel\terr%\tNetFootprintArea kernel\tplan_shadow\tbase_contact")
    for case in ("wall_plain", "wall_door", "wall_multi", "xf_wall_rot", "neg_overlap_wall"):
        cl, kr = CLOSED[case], k[case]
        g, n = f(kr["kernel_qto_GrossSideArea"]), f(kr["kernel_qto_NetSideArea"])
        fp = f(kr["kernel_qto_NetFootprintArea"])
        print(f"{case}\t{cl['GrossSideArea']:.4f}\t{g:.4f}\t{100 * (g / cl['GrossSideArea'] - 1):+.1f}\t{cl['NetSideArea']:.4f}\t{n:.4f}\t{100 * (n / cl['NetSideArea'] - 1):+.1f}\t{fp:.4f}\t{cl['plan_shadow']:.4f}\t{cl['base_contact']:.4f}")

    print("\n# Table D: section_plane loops -- shoelace of the kernel's loops vs closed form")
    loops = defaultdict(lambda: defaultdict(list))
    for line in open(f"{OUT}/sections.tsv"):
        case, i, u, v = line.split("\t")
        loops[case][int(i)].append((float(u), float(v)))
    print("case\tclosed_area\tsum_signed\tsum_abs\tloops(closed)\tloops(kernel)\tverdict")
    for case, (area, nl) in SECTION_CLOSED.items():
        ls = loops.get(case, {})
        signed = sum(shoelace(p) for p in ls.values())
        absum = sum(abs(shoelace(p)) for p in ls.values())
        ok = abs(signed - area) < 1e-9 and (nl is None or nl == len(ls))
        fails += not ok
        print(f"{case}\t{area:.6f}\t{signed:.6f}\t{absum:.6f}\t{nl}\t{len(ls)}\t{'PASS' if ok else 'FAIL'}")
    print(f"section_box_z0_on_face\t(plane on a face)\t{k['section_box_z0_on_face'].get('kernel_section')}")

    print("\n# Table E: contours -- every corner evaluated on the bilinear interpolant and on the analytic surface")
    chains = defaultdict(list)
    for line in open(f"{OUT}/contours.tsv"):
        case, i, level, closed, x, y, z = line.rstrip("\n").split("\t")
        chains[(case, int(i))].append((float(level), float(x), float(y), float(z)))
    print("case\tchains\tcorners\tmax|bilinear-level|\tmax|analytic-level|\tmax|z-level|")
    for kind in ("plane", "hypar", "parab"):
        sf = SURF[kind]
        n, d = GRID[kind]
        def bil(x, y):
            i = min(int(x // d), n - 2); j = min(int(y // d), n - 2)
            u = x / d - i; v = y / d - j
            z00, z10, z01, z11 = sf(i * d, j * d), sf((i + 1) * d, j * d), sf(i * d, (j + 1) * d), sf((i + 1) * d, (j + 1) * d)
            return (1 - u) * (1 - v) * z00 + u * (1 - v) * z10 + (1 - u) * v * z01 + u * v * z11
        mb = ma = mz = 0.0
        cnt = nch = 0
        for (case, i), pts in chains.items():
            if case != "contour_" + kind:
                continue
            nch += 1
            for level, x, y, z in pts:
                cnt += 1
                mb = max(mb, abs(bil(x, y) - level)); ma = max(ma, abs(sf(x, y) - level)); mz = max(mz, abs(z - level))
        print(f"contour_{kind}\t{nch}\t{cnt}\t{mb:.2e}\t{ma:.2e}\t{mz:.2e}")

    print("\n# Table F: OBJ (second exporter) per-object volume vs STL volume")
    objs = read_obj(f"{OUT}/document.obj")
    print("object\tobj_V\tstl_V\tnonmanifold\tmisoriented")
    for name in ("box_4x3x2.5", "wall_door", "wall_multi", "xf_wall_rot"):
        mo = measure(objs[name]); ms = measure(read_stl(f"{OUT}/{name}.stl"))
        print(f"{name}\t{mo['volume']:.9g}\t{ms['volume']:.9g}\t{mo['nonmanifold_edges']}\t{mo['misoriented_edges']}")

    print("\n# Table G: negative set -- refused with a typed error, or built?")
    for case, kr in k.items():
        if case.startswith("neg_") or case.startswith("xf_mirror") or case.startswith("xf_flatten") or case.startswith("pos_"):
            for m_, v in kr.items():
                if m_ in ("outcome", "first", "second"):
                    print(f"{case}\t{m_}\t{v}")
    print("\n# Table H: the wall quantities as written into the exported IFC file")
    for line in open(f"{OUT}/document.ifc"):
        if "IFCQUANTITYAREA('GrossSideArea'" in line or "IFCQUANTITYAREA('NetSideArea'" in line:
            print(line.strip())
    print(f"\nFAILS (tables A and D): {fails}")
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
