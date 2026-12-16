#!/usr/bin/env python3
"""Stdlib reading of an ESRI ASCII grid, for a diff against the kernel probe.
Text row 0 is the NORTH edge (ESRI convention). Agent-written stand-in for
GDAL's AAIGrid driver; not an independent oracle."""
import sys

hdr, vals = {}, []
for line in open(sys.argv[1]):
    t = line.split()
    if not t:
        continue
    if t[0][0].isalpha():
        hdr[t[0].lower()] = float(t[1])
    else:
        vals.append([float(x) for x in t])
nc, nr, nd = int(hdr["ncols"]), int(hdr["nrows"]), hdr.get("nodata_value")
flat = [v for row in vals for v in row if v != nd]
print("header", hdr)
print("rows read", len(vals), "cols in row0", len(vals[0]))
print("min", min(flat), "max", max(flat), "mean %.6f" % (sum(flat) / len(flat)),
      "nodata", sum(1 for row in vals for v in row if v == nd))
print("corner_SW", vals[nr - 1][0], "SE", vals[nr - 1][nc - 1], "NW", vals[0][0], "NE", vals[0][nc - 1])
