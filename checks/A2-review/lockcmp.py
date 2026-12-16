#!/usr/bin/env python3
"""Compare (name, version) package sets of two Cargo.lock files. Stdlib only."""
import sys


def pkgs(path):
    out, name = set(), None
    for line in open(path):
        line = line.strip()
        if line.startswith("name = "):
            name = line.split('"')[1]
        elif line.startswith("version = ") and name is not None:
            out.add((name, line.split('"')[1]))
            name = None
    return out


probe, tag = pkgs(sys.argv[1]), pkgs(sys.argv[2])
print("in probe, not in tag:", sorted(probe - tag))
print("probe packages:", len(probe), "tag packages:", len(tag))
