#!/usr/bin/env python3
"""Production-only line coverage from an lcov export (stdlib only).

Usage: python3 -I cov_prod.py <lcov.info> <crate-src-root> <out.tsv>

Masks out every `#[cfg(test)]` item (brace-matched) and every file reached
only through `#[cfg(test)] mod x;`, so a test module's own lines do not count
as covered production code.  Prints per-area and per-file production line
coverage; writes the per-file table to <out.tsv>.
"""
import collections
import os
import re
import sys

LCOV, ROOT, OUT = sys.argv[1:4]
ROOT = os.path.realpath(ROOT)


def strip(line):
    line = re.sub(r"'(\\.|[^\\'])'", "' '", line)        # char literals
    line = re.sub(r'"([^"\\]|\\.)*"', '""', line)         # string literals
    return line.split("//")[0]


def test_mask(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    mask, test_files = set(), set()
    i = 0
    while i < len(lines):
        if re.match(r"^\s*#\[cfg\(test\)\]", lines[i]):
            j = i + 1
            while j < len(lines) and re.match(r"^\s*#\[", lines[j]):
                j += 1
            m = re.match(r"^\s*(pub(\(\w+\))?\s+)?mod\s+(\w+)\s*;", lines[j] if j < len(lines) else "")
            if m:
                d = os.path.dirname(path)
                stem = os.path.splitext(os.path.basename(path))[0]
                base = d if stem in ("mod", "lib") else os.path.join(d, stem)
                test_files |= {os.path.join(base, m.group(3) + ".rs"),
                               os.path.join(base, m.group(3), "mod.rs")}
                mask.update(range(i + 1, j + 2))
                i = j + 1
                continue
            depth, k, opened = 0, j, False
            while k < len(lines):
                s = strip(lines[k])
                depth += s.count("{") - s.count("}")
                opened = opened or "{" in s
                if opened and depth <= 0:
                    break
                if not opened and s.rstrip().endswith(";"):
                    break
                k += 1
            mask.update(range(i + 1, k + 2))  # 1-based, inclusive
            i = k + 1
            continue
        i += 1
    return mask, test_files


recs, cur = {}, None
for ln in open(LCOV, encoding="utf-8"):
    ln = ln.rstrip("\n")
    if ln.startswith("SF:"):
        cur = os.path.realpath(ln[3:])
        recs.setdefault(cur, {"da": {}, "fn": {}, "fnda": collections.Counter()})
    elif ln.startswith("DA:") and cur:
        a, b = ln[3:].split(",")[:2]
        recs[cur]["da"][int(a)] = max(recs[cur]["da"].get(int(a), 0), int(b))
    elif ln.startswith("FN:") and cur:
        a, name = ln[3:].split(",", 1)
        recs[cur]["fn"][name] = int(a)
    elif ln.startswith("FNDA:") and cur:
        a, name = ln[5:].split(",", 1)
        recs[cur]["fnda"][name] += int(a)

masks, test_files = {}, set()
# scan EVERY source file (a mod.rs with no executable code has no lcov record
# but may still declare `#[cfg(test)] mod tests;`)
for dirpath, _, names in os.walk(ROOT):
    for nm in names:
        if nm.endswith(".rs"):
            path = os.path.realpath(os.path.join(dirpath, nm))
            masks[path], tf = test_mask(path)
            test_files |= tf

per_file, per_area = [], collections.defaultdict(lambda: [0, 0, 0, 0])
for path, r in sorted(recs.items()):
    if not path.startswith(ROOT + "/") or path in test_files:
        continue
    rel = path[len(ROOT) + 1:]
    m = masks.get(path, set())
    lines = {k: v for k, v in r["da"].items() if k not in m}
    hit = sum(1 for v in lines.values() if v > 0)
    fns = {n: l for n, l in r["fn"].items() if l not in m}
    fhit = sum(1 for n in fns if r["fnda"][n] > 0)
    parts = rel.split("/")
    area = "/".join(parts[:2]) if len(parts) > 2 else parts[0]
    a = per_area[area]
    a[0] += len(lines); a[1] += hit; a[2] += len(fns); a[3] += fhit
    per_file.append((rel, len(lines), hit, len(fns), fhit))

with open(OUT, "w") as fh:
    fh.write("file\tprod_lines\tprod_lines_hit\tline_pct\tprod_fns\tprod_fns_hit\tfn_pct\n")
    for rel, n, h, f, fh_ in per_file:
        fh.write(f"{rel}\t{n}\t{h}\t{100*h/max(n,1):.1f}\t{f}\t{fh_}\t{100*fh_/max(f,1):.1f}\n")

tl = sum(x[1] for x in per_file); th = sum(x[2] for x in per_file)
tf = sum(x[3] for x in per_file); tfh = sum(x[4] for x in per_file)
print(f"PRODUCTION (crate/src, test items masked): lines {th}/{tl} = {100*th/tl:.2f}%  "
      f"functions {tfh}/{tf} = {100*tfh/tf:.2f}%")
print(f"test-only files excluded: {sorted(os.path.relpath(p, ROOT) for p in test_files if os.path.exists(p))}")
print("\narea\tprod_lines\tline_pct\tprod_fns\tfn_pct")
for area, (n, h, f, fh_) in sorted(per_area.items(), key=lambda kv: kv[1][1] / max(kv[1][0], 1)):
    print(f"{area}\t{n}\t{100*h/max(n,1):.1f}\t{f}\t{100*fh_/max(f,1):.1f}")
print("\nlowest-covered files with >=150 production lines:")
for rel, n, h, f, fh_ in sorted((x for x in per_file if x[1] >= 150), key=lambda x: x[2] / x[1])[:15]:
    print(f"  {rel}\t{n}\t{100*h/n:.1f}%")
