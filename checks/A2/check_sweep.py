#!/usr/bin/env python3
"""Check the seeded random-wall sweep: closed forms from the authors' own
parameters (sweep_params.txt) vs the kernel (sweep.tsv) vs exported STL.
Python 3 stdlib only; imports the mesh measures from check_mesh.py by path."""
import importlib.util
import os
import sys
from collections import Counter

OUT = sys.argv[1]
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("cm", os.path.join(here, "check_mesh.py"))
sys_argv = sys.argv
sys.argv = [sys.argv[0], OUT]
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)
sys.argv = sys_argv

params = {}
for line in open(f"{OUT}/sweep_params.txt"):
    f = line.split()
    L, T, H = float(f[1]), float(f[2]), float(f[3])
    n = int(f[7])
    wins = [(float(f[9 + 4 * i]), float(f[11 + 4 * i])) for i in range(n)]  # (w, h)
    k = 8 + 4 * n
    doors = [] if f[k] == "-" else [(float(f[k + 1]), float(f[k + 2]))]
    params[f[0]] = (cm.wall(L, T, H, windows=wins, doors=doors), wins, doors)

tally = Counter()
worst = {"kernel_vol": 0.0, "stl_vol_over_bound": 0.0, "gross_err": [], "net_err": []}
fails = []
for line in open(f"{OUT}/sweep.tsv"):
    f = line.rstrip("\n").split("\t")
    cid, status = f[0], f[1]
    cl, wins, doors = params[cid]
    if status != "ok":
        tally["refused/failed: " + status.split("(")[0]] += 1
        fails.append((cid, status))
        continue
    kv, defects, gross, net = float(f[2]), int(f[3]), float(f[4]), float(f[5])
    m = cm.measure(cm.read_stl(f"{OUT}/sweep/{cid}.stl"))
    ok_k = abs(kv - cl["volume"]) <= 1e-9 * max(1.0, cl["volume"])
    ok_m = abs(m["volume"] - cl["volume"]) <= cm.f32_bound(m) and abs(m["area"] - cl["area"]) <= cm.f32_area_bound(m)
    ok_t = (m["nonmanifold_edges"] == 0 and m["misoriented_edges"] == 0 and m["degenerate"] == 0
            and m["bad_normals"] == 0 and m["components"] == 1 and m["comp"][0]["genus"] == cl["genus"] and m["volume"] > 0)
    tally["kernel volume == closed form"] += ok_k
    tally["STL volume+area == closed form (within f32 bound)"] += ok_m
    tally["STL closed 2-manifold, oriented, genus == #windows"] += ok_t
    tally["validate.rs: zero defects"] += defects == 0
    tally["built"] += 1
    tally["GrossSideArea == L*H (IFC def.)"] += abs(gross - cl["GrossSideArea"]) < 1e-6
    tally["NetSideArea == L*H - sum(openings)"] += abs(net - cl["NetSideArea"]) < 1e-6
    worst["kernel_vol"] = max(worst["kernel_vol"], abs(kv - cl["volume"]) / cl["volume"])
    worst["gross_err"].append(100 * (gross / cl["GrossSideArea"] - 1))
    worst["net_err"].append(100 * (net / cl["NetSideArea"] - 1))
    if not (ok_k and ok_m and ok_t and defects == 0):
        fails.append((cid, f"k={ok_k} m={ok_m} t={ok_t} d={defects} genus={[c['genus'] for c in m['comp']]}"))

print(f"cases: {len(params)}")
for key, v in sorted(tally.items()):
    print(f"{key}\t{v}")
print(f"max kernel volume rel. error\t{worst['kernel_vol']:.1e}")
if worst["gross_err"]:
    g, n = sorted(worst["gross_err"]), sorted(worst["net_err"])
    print(f"GrossSideArea error %: min {g[0]:+.1f} median {g[len(g)//2]:+.1f} max {g[-1]:+.1f}")
    print(f"NetSideArea   error %: min {n[0]:+.1f} median {n[len(n)//2]:+.1f} max {n[-1]:+.1f}")
for cid, why in fails[:15]:
    print(f"NOT-OK {cid}\t{why}")
sys.exit(1 if fails else 0)
