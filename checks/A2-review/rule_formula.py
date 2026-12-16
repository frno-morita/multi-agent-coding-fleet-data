#!/usr/bin/env python3
"""Reviewer probe: is the kernel's wall-area defect EXACTLY the closed form of
its own rule (half the cut solid's boundary; net = that minus each opening's
largest vertical face; footprint = all downward faces)?

Predicted, for an L x T x H wall with through windows (w,h) and base doors (w,h):
  gross_rule = LH + TH + LT - sum_all(w h) + sum_win (w+h) T + sum_door h T
  net_rule   = gross_rule - sum_all(w h)
  fp_rule    = LT + sum_win w T            (window heads face down; a door's
                                            lost base and its head cancel)
IFC4 ADD2 TC1 Qto_WallBaseQuantities (buildingSMART, pinned commit 516be97c):
  GrossSideArea = LH ; NetSideArea = LH - sum_all(w h) ; NetFootprintArea <= LT

Usage: python3 -I rule_formula.py <dir with sweep_params.txt and sweep.tsv>
"""
import sys

out = sys.argv[1]
P = {}
for line in open(f"{out}/sweep_params.txt"):
    f = line.split()
    L, T, H = float(f[1]), float(f[2]), float(f[3])
    n = int(f[7])
    wins = [(float(f[9 + 4 * i]), float(f[11 + 4 * i])) for i in range(n)]
    k = 8 + 4 * n
    doors = [] if f[k] == "-" else [(float(f[k + 1]), float(f[k + 2]))]
    P[f[0]] = (L, T, H, wins, doors)

match = {"gross": 0, "net": 0, "fp": 0}
worst = {"gross": 0.0, "net": 0.0, "fp": 0.0}
fp_over_plan = 0
n = 0
for line in open(f"{out}/sweep.tsv"):
    f = line.rstrip("\n").split("\t")
    L, T, H, wins, doors = P[f[0]]
    gross, net, fp = float(f[4]), float(f[5]), float(f[6])
    sw = sum(w * h for w, h in wins + doors)
    g = L * H + T * H + L * T - sw + sum((w + h) * T for w, h in wins) + sum(h * T for w, h in doors)
    pred = {"gross": g, "net": g - sw, "fp": L * T + sum(w * T for w, h in wins)}
    got = {"gross": gross, "net": net, "fp": fp}
    for key in pred:
        e = abs(got[key] - pred[key])
        worst[key] = max(worst[key], e)
        match[key] += e < 1e-9
    fp_over_plan += fp > L * T + 1e-9
    n += 1
print(f"cases {n}")
for key in ("gross", "net", "fp"):
    print(f"kernel {key} == closed form of its own rule: {match[key]}/{n}  (max abs diff {worst[key]:.1e})")
print(f"NetFootprintArea exceeds the wall's whole plan L*T: {fp_over_plan}/{n}")
