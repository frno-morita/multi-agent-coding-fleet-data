#!/usr/bin/env python3
"""Compare the results of run.sh with Tables 8 and 9 of the paper.

Every row reads its value from the output of a check and sets it against the value
that the paper prints. "same" means equal at the precision of the paper. The rows
are written to <work>/results.tsv, and the exit code is 0 only if all are the same.

Usage: python3 -I report.py <work folder>      Python 3.9 standard library only.
"""
import json
import re
import sys
from pathlib import Path

WORK = Path(sys.argv[1])
OUT = WORK / "results"
rows = []


def text(name):
    return (OUT / f"{name}.txt").read_text()


def row(table, check, paper, find):
    """find() returns the value as the paper writes it, or raises if it is not there."""
    try:
        found = find()
    except Exception as e:  # a missing or changed output is a difference, not a crash
        found = f"no result ({type(e).__name__})"
    rows.append((table, check, paper, found, "same" if found == paper else "DIFFERENT"))


def section(letter):
    """The tab-separated lines of one table of check_mesh.py's report, without its header."""
    part = re.search(rf"^# Table {letter}: .*?\n(.*?)(?=^# Table |\Z)", text("solids-report"), re.M | re.S)[1]
    return [line.split("\t") for line in part.strip().splitlines()]


def solids():
    t = section("A")[1:]
    failed = [r[0] for r in t if r[-1] != "PASS"]
    return f"{len(t) - len(failed)} of {len(t)} match; not: {', '.join(failed)}"


def walls(name):
    count = dict(re.findall(r"^(.+?)\t(\d+)$", text(name), re.M))
    n = int(re.search(r"^cases: (\d+)", text(name), re.M)[1])
    must = ["built", "kernel volume == closed form", "validate.rs: zero defects",
            "STL volume+area == closed form (within f32 bound)",
            "STL closed 2-manifold, oriented, genus == #windows"]
    return f"{min(int(count[m]) for m in must)} of {n} match"


def points(name):
    m = re.search(r"points tested (\d+)\s+mismatches (\d+)", text(name))
    return int(m[1]), int(m[2])


def refusals():
    cases = {}
    for r in section("G"):
        cases.setdefault(r[0], []).append(r[-1])
    panics = sum("panic" in v.lower() for vs in cases.values() for v in vs)
    refused = sum(any(v.startswith("Err(") for v in vs) for vs in cases.values())
    return f"{refused} of {len(cases)} refused, {len(cases) - refused} built, {panics} crashes"


def sections():
    verdicts = [r[-1] for r in section("D")[1:] if r[-1] in ("PASS", "FAIL")]
    return f"{verdicts.count('PASS')} of {len(verdicts)} match"


def contours():
    t = section("E")[1:]
    total = sum(int(r[2]) for r in t)
    return f"{sum(int(r[2]) for r in t if float(r[3]) <= 1e-6)} of {total} corners"


def repeat():
    lines = text("repeat").splitlines()
    return f"{sum(line.startswith('same ') for line in lines)} of {len(lines)} files identical"


def fuzz():
    total = panics = 0
    for t in ("dxf", "dem"):
        s = text(f"fuzz-{t}")
        total += int(re.search(r"iterations=(\d+)", s)[1])
        panics += int(re.search(r"panicking_inputs=(\d+)", s)[1])
    print(f"fuzzed inputs in this run: {total:,} (the paper's run: 32 million)\n")
    return f"{panics} crashes"


def side_area():
    right = [int(re.search(rf"^{k}.*?\t(\d+)$", text("rotated-report"), re.M)[1]) for k in ("GrossSideArea ==", "NetSideArea ==")]
    n = int(re.search(r"^cases: (\d+)", text("rotated-report"), re.M)[1])
    return f"wrong for {n - max(right)} of {n} walls"


def asserted_area():
    source = (WORK / "study-end/crate/src/model/quantities.rs").read_text()
    asserted = re.search(r"\(gross - ([\d.]+)\)\.abs\(\) < 1e-9", source)[1]
    closed = float(re.search(r"wall 6x0\.3x3: GrossSideArea \S+ \(closed form L\*H = ([\d.]+)\)", text("oracle"))[1])
    return f"{asserted} m2 asserted, {closed:g} m2 right"


def footprint():
    r = next(r for r in section("C") if r[0] == "wall_multi")
    return f"{float(r[7]):.2f} m2, right is {float(r[8]):.1f} m2"


def ifc():
    return json.loads(text("exports-inspect"))["ifc"]


def quantity_sets():
    d = ifc()
    bad = sum(n for layout, n in d["elementquantity_attribute_layout"].items() if "slot6(Quantities)='$'" in layout)
    return f"{bad} of {d['census']['IFCELEMENTQUANTITY']} malformed"


def upper_level():
    box = [p for p in ifc()["products"].values() if p["class"] == "IFCBUILDINGELEMENTPROXY"
           and p["world_bbox"][0][0] == 60.0][0]
    obj = json.loads(text("exports-inspect"))["obj"]["objects"]["Generic-8"]
    return f"{obj['bbox'][0][2] - box['world_bbox'][0][2]:.1f} m too low"


def space():
    return "crashes" if "space export: PANICKED" in text("oracle") else "does not crash"


def outside_grid():
    inside, south = (line.split(": ", 1)[1] for line in text("outside-grid").strip().splitlines())
    if not re.fullmatch(r"[1-9]\d* triangles", inside):
        return f"control failed: {inside}"
    return "crashes" if south == "PANICKED" else f"does not crash ({south})"


def terrain():
    worst = max(float(r[5]) / float(r[1]) - 1 for r in section("B")[1:])
    return f"{100 * worst:+.2f}% at worst"


def far():
    closed = 8 * 0.3 * 2.8 + 4.25 * 3.1 * 3
    part = text("far").split("offset=6500000")[1]
    stl = float(re.search(r"stl\[.*?volume=([\d.]+)", part)[1])
    return f"{100 * (stl / closed - 1):+.1f}% in volume"


def openings():
    t = [line.split("\t") for line in text("openings-obj").splitlines()]
    o = [r for r in t if r[0].startswith("Opening-")]
    return f"{sum(r[6] == 'True' and float(r[7]) > 0 for r in o)} of {len(o)} openings are solids"


row(8, "Fixed solids against closed forms", "13 of 15 match; not: terrain_hypar, terrain_parab", solids)
row(8, "Random walls, rotated after the cut", "300 of 300 match", lambda: walls("rotated-report"))
row(8, "Oblique walls, cut in place", "300 of 300 match", lambda: walls("oblique-report"))
row(8, "Points inside or outside the solid", "0 mismatches in 288,513 points",
    lambda: "{1} mismatches in {0:,} points".format(*points("points")))
row(8, "Control: reference shifted by 5 mm", "424 mismatches", lambda: f"{points('points-control')[1]} mismatches")
row(8, "Malformed input to the kernel", "21 of 23 refused, 2 built, 0 crashes", refusals)
row(8, "Sections against closed forms", "6 of 6 match", sections)
row(8, "Terrain contours lie on their level", "318 of 318 corners", contours)
row(8, "Repeatability of the exported geometry", "20 of 20 files identical", repeat)
row(8, "Random input to two importers", "0 crashes", fuzz)
row(9, "Side area of a wall", "wrong for 300 of 300 walls", side_area)
row(9, "Area asserted by an agent-written test", "20.7 m2 asserted, 18 m2 right", asserted_area)
row(9, "Footprint of a wall with openings", "2.48 m2, right is 2.0 m2", footprint)
row(9, "Quantity sets in the IFC export", "8 of 8 malformed", quantity_sets)
row(9, "Box on an upper level in the IFC export", "3.2 m too low", upper_level)
row(9, "IFC export of a space with a solid", "crashes", space)
row(9, "Tessellation of an outline outside the grid", "crashes", outside_grid)
row(9, "Terrain volume against the documented one", "+0.19% at worst", terrain)
row(9, "STL of a model 6,500 km from the origin", "-12.4% in volume", far)
row(9, "Openings in the mesh exports", "2 of 2 openings are solids", openings)

if (OUT / "tests.txt").exists():
    def tests():
        n = [sum(map(int, c)) for c in zip(*re.findall(r"^test result: \S+ (\d+) passed; (\d+) failed; (\d+) ignored", text("tests"), re.M))]
        return f"{n[0]:,} passed, {n[1]} failed, {n[2]} ignored"
    row("-", "The fleet's own test suite", "2,396 passed, 0 failed, 5 ignored", tests)

with open(WORK / "results.tsv", "w", encoding="utf-8") as f:
    f.write("table\tcheck\tpaper\tthis run\tcomparison\n")
    f.writelines("\t".join(map(str, r)) + "\n" for r in rows)
wide = [max(len(str(r[i])) for r in rows) for i in range(4)]
for r in rows:
    print("Table" if r[0] != "-" else "     ", "  ".join(str(c).ljust(w) for c, w in zip(r, wide)), r[4])
same = sum(r[4] == "same" for r in rows)
print(f"\n{same} of {len(rows)} results are the ones in the paper. Table: {WORK / 'results.tsv'}")
sys.exit(same != len(rows))
