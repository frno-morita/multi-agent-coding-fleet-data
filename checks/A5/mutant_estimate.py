#!/usr/bin/env python3
"""Rough cargo-mutants mutant-count estimate (no cargo-mutants installed).

For each file: production lines = lines before the first top-level
`#[cfg(test)]`; counts `fn` items, binary comparison/arithmetic/logical
operators and unary `!` in production lines with comments and string
literals stripped. cargo-mutants (v25.x) emits roughly: 1-3 return-value
replacements per non-trivial fn, ~1-3 per binary operator, 1 per unary `!`/`-`.
We report a LOW (1 per fn + 1 per op) and HIGH (2 per fn + 2 per op) bracket.
Usage: python3 -I mutant_estimate.py <crate/src> <relpath>...
"""
import re
import sys

root = sys.argv[1]
BIN = re.compile(r"(==|!=|<=|>=|&&|\|\||(?<![-=<>!])[<>](?![=>-])|(?<![+\-*/%=!<>&|^])[+\-*/%](?![=>]))")
tot = [0, 0, 0, 0]
print("file\tprod_lines\tfns\tops\tlow\thigh")
for rel in sys.argv[2:]:
    src = open(f"{root}/{rel}", encoding="utf-8").read().splitlines()
    prod = []
    for ln in src:
        if re.match(r"^#\[cfg\(test\)\]", ln):
            break
        prod.append(ln)
    fns = ops = 0
    for ln in prod:
        s = ln.split("//")[0]
        s = re.sub(r'"([^"\\]|\\.)*"', '""', s)
        if not s.strip():
            continue
        if re.search(r"\bfn\s+\w+", s):
            fns += 1
            continue  # signature line: generics/arrows are not operators
        ops += len(BIN.findall(s))
    low, high = fns + ops, 2 * fns + 2 * ops
    tot = [tot[0] + len(prod), tot[1] + fns, tot[2] + ops, tot[3] + 0]
    print(f"{rel}\t{len(prod)}\t{fns}\t{ops}\t{low}\t{high}")
print(f"TOTAL\t{tot[0]}\t{tot[1]}\t{tot[2]}\t{tot[1]+tot[2]}\t{2*tot[1]+2*tot[2]}")
