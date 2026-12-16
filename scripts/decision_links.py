#!/usr/bin/env python3
"""Extract which decision records cite which, from PLAN.md in the study repository.

A record cites another when its decision or rationale text names it (``D73``). The
output is one row per (citing, cited) pair:

    analysis/decision-links.tsv
        citing, cited, citing_bucket, cited_bucket, earlier

``earlier`` is 1 when the cited record has the lower number, i.e. was recorded first;
the handful of forward references are later edits to an old record's text. Buckets
come from analysis/decision-buckets.tsv, exactly as in decision_timeline.py, whose
record parser this script reuses.

Usage
-----
    python3 scripts/decision_links.py [--repo code/northern-lights] [--rev e032454]
"""

import argparse
import collections
import csv
import pathlib
import re
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from decision_timeline import BUCKETS, buckets, records  # noqa: E402

REFERENCE = re.compile(r"\bD(\d+)\b")


def links(recs):
    """Sorted (citing, cited) pairs between known records, self-references dropped."""
    pairs = set()
    for rid, (decision, rationale) in recs.items():
        for number in REFERENCE.findall(decision + " " + rationale):
            cited = f"D{number}"
            if cited != rid and cited in recs:
                pairs.add((rid, cited))
    return sorted(pairs, key=lambda p: (int(p[0][1:]), int(p[1][1:])))


def chain_depths(pairs):
    """Longest chain of earlier records reachable from each record (0 = cites none)."""
    cites = collections.defaultdict(set)
    for citing, cited in pairs:
        if int(cited[1:]) < int(citing[1:]):
            cites[citing].add(cited)
    depth = {}

    def walk(rid):
        if rid not in depth:
            depth[rid] = 1 + max(map(walk, cites[rid])) if cites[rid] else 0
        return depth[rid]

    for rid in list(cites):
        walk(rid)
    return depth


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="code/northern-lights")
    ap.add_argument("--rev", default="e032454", help="commit at the end of the study window")
    ap.add_argument("--out", default="analysis")
    args = ap.parse_args()

    repo, out = pathlib.Path(args.repo), pathlib.Path(args.out)
    if not (repo / ".git").exists():
        sys.exit(f"{repo} is not checked out -- run: git submodule update --init")

    recs = records(repo, args.rev)
    bucket = buckets(out / "decision-buckets.tsv")
    missing = set(recs) - set(bucket)
    if missing:
        sys.exit(f"no bucket assigned for: {', '.join(sorted(missing))}")

    pairs = links(recs)
    with (out / "decision-links.tsv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["citing", "cited", "citing_bucket", "cited_bucket", "earlier"])
        for citing, cited in pairs:
            w.writerow([citing, cited, bucket[citing][0], bucket[cited][0],
                        int(int(cited[1:]) < int(citing[1:]))])

    depth = chain_depths(pairs)
    backward = [(a, b) for a, b in pairs if int(b[1:]) < int(a[1:])]
    print(f"{len(recs)} records at {args.rev}: {len(pairs)} citations, "
          f"{len(backward)} to an earlier record")
    for b in BUCKETS:
        ids = [r for r in recs if bucket[r][0] == b]
        if not ids:
            continue
        citing = {a for a, _ in backward if bucket[a][0] == b}
        own = sum(1 for a, c in backward if bucket[a][0] == b and bucket[c][0] == b)
        total = sum(1 for a, _ in backward if bucket[a][0] == b)
        depths = sorted(depth.get(r, 0) for r in ids)
        print(f"  {b:2s}: n={len(ids):3d}  cite an earlier record {len(citing):3d} "
              f"({100 * len(citing) / len(ids):3.0f}%)  citations {total:3d} "
              f"({own} within the bucket)  chain depth median {statistics.median(depths):g}, "
              f"max {depths[-1]}")
    print(f"wrote {out / 'decision-links.tsv'}")


if __name__ == "__main__":
    main()
