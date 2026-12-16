#!/usr/bin/env python3
"""Build the decision-record timeline from PLAN.md and the git history.

Reads the decision log out of the study repository (a submodule of this one),
dates every record, joins the bucket assignment in analysis/decision-buckets.tsv,
and writes two tables:

    analysis/decisions.tsv          one row per decision record
    analysis/decision-timeline.tsv  records per day, by bucket

Buckets
-------
Two buckets, and a residue that is listed by id and not compared as a group (``BUCKETS``
below; the full definitions and the tie-break are in scripts/README.md, the reason for
each assignment in analysis/decision-buckets.md):

    CF  coordination/fleet   how agent sessions divide, claim, hand over, check and land
                             work, identify themselves, report to the operator, and are
                             launched, routed and measured
    P   product              the CAD application itself
    O   other                repository practice that would bind a lone developer equally,
                             or a record that decides both

Dating rule
-----------
A record's date is the date it states about itself -- "User-directed, 2026-08-07",
"Measured 2026-08-06" -- and, where it states none, the date of the first commit in
which the record appears in PLAN.md. The two differ for 15 of 101 records, twelve of
them one batch decided on 7 Aug and committed at 13:47 on 8 Aug, so the rule matters:
first-commit dates alone move a day's worth of decisions onto the following day. Two of
the 15 are D90 ("User-stated premise 2026-08-14"), the question-placement rule, which
was committed on 15 Aug, and D97 ("Settled by TOOL-154 2026-08-14"), a product record
that was written into the log on 16 Aug.

Buckets are assigned by a human in analysis/decision-buckets.tsv, not derived here.
Keyword classification was tried and rejected: it put records such as D91 (a
perf-capture harness in its own repository) in the coordination bucket on the strength
of the words "repository" and "dependencies".

Usage
-----
    python3 scripts/decision_timeline.py [--repo code/northern-lights] [--rev e032454]
"""

import argparse
import collections
import csv
import pathlib
import re
import subprocess
import sys

RECORD = re.compile(r"^\| (D\d+) \| (.*?) \| (.*) \|\s*$", re.M)
SELF_DATED = re.compile(
    r"(?:User-directed|user-directed|User-stated premise|Measured|Taken by \S+|Settled by \S+|Recorded from the)"
    r"[^.]{0,40}?(20\d\d-\d\d-\d\d)"
)

#: Bucket codes of analysis/decision-buckets.tsv, in reporting order:
#: code -> (column of decision-timeline.tsv, display label). The one place they are
#: spelled out; telemetry.py and the figure scripts take them from here.
BUCKETS = {
    "CF": ("coordination_fleet", "Coordination/Fleet"),
    "P": ("product", "Product"),
    "O": ("other", "Other"),
}


def git(repo, *args):
    # git writes PLAN.md out as UTF-8; without an explicit encoding Python decodes it with
    # the locale's code page, which on Windows (cp1252) fails on the first curly quote.
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
        check=True,
    ).stdout


def records(repo, rev):
    """Every decision record in PLAN.md at rev, as {id: (decision, rationale)}."""
    plan = git(repo, "show", f"{rev}:PLAN.md")
    return {m.group(1): (m.group(2), m.group(3)) for m in RECORD.finditer(plan)}


def first_seen(repo, rev):
    """The date each record first appears in PLAN.md, walking the history forward."""
    log = git(repo, "log", "--reverse", "--format=%H %cI", rev, "--", "PLAN.md")
    seen = {}
    for line in log.splitlines():
        if not line.strip():
            continue
        sha, when = line.split()
        for rid in re.findall(r"^\| (D\d+) ", git(repo, "show", f"{sha}:PLAN.md"), re.M):
            seen.setdefault(rid, (sha, when))
    return seen


def buckets(path):
    """{id: (bucket, coder)} from the bucket file: a plain TSV with one header row."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or line.startswith("id\t"):
            continue
        rid, bucket, coder, _ = line.split("\t", 3)
        out[rid] = (bucket, coder)
    unknown = sorted({b for b, _ in out.values()} - set(BUCKETS))
    if unknown:
        sys.exit(f"{path}: unknown bucket code(s) {', '.join(unknown)}; "
                 f"expected {', '.join(BUCKETS)}")
    return out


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
    seen = first_seen(repo, args.rev)
    bucket = buckets(out / "decision-buckets.tsv")

    missing = set(recs) - set(bucket)
    if missing:
        sys.exit(f"no bucket assigned for: {', '.join(sorted(missing))}")

    rows = []
    for rid in sorted(recs, key=lambda r: int(r[1:])):
        decision, rationale = recs[rid]
        declared = SELF_DATED.search(rationale)
        declared = declared.group(1) if declared else ""
        committed = seen[rid][1][:10]
        rows.append(
            {
                "id": rid,
                "bucket": bucket[rid][0],
                "coder": bucket[rid][1],
                "date": declared or committed,
                "date_source": "self-declared" if declared else "first commit",
                "date_committed": committed,
                "commit": seen[rid][0][:8],
                "cites_measurement": int(bool(re.search(r"[Mm]easure", rationale))),
                "user_directed": int(bool(re.search(r"[Uu]ser-directed", rationale))),
                "cites_earlier_decision": int(bool(re.search(r"\bD\d+\b", rationale))),
                "chars": len(rationale),
                "decision": re.sub(r"\*\*|`|\t", "", decision)[:120],
            }
        )

    out.mkdir(exist_ok=True)
    with (out / "decisions.tsv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter="\t")
        w.writeheader()
        w.writerows(rows)

    per_day = collections.defaultdict(collections.Counter)
    for r in rows:
        per_day[r["date"]][r["bucket"]] += 1
    with (out / "decision-timeline.tsv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["date", *(column for column, _ in BUCKETS.values()), "total"])
        for day in sorted(per_day):
            c = per_day[day]
            w.writerow([day, *(c[b] for b in BUCKETS), sum(c.values())])

    tally = collections.Counter(r["bucket"] for r in rows)
    skew = sum(1 for r in rows if r["date_source"] == "self-declared" and r["date"] != r["date_committed"])
    print(f"{len(rows)} records at {args.rev}: "
          + ", ".join(f"{b}={tally[b]} {label.lower()}" for b, (_, label) in BUCKETS.items()))
    print(f"dated from own text: {sum(1 for r in rows if r['date_source'] == 'self-declared')}; "
          f"differing from the commit date: {skew}")
    for b in BUCKETS:
        n = [r for r in rows if r["bucket"] == b]
        if not n:
            continue
        m = sum(r["cites_measurement"] for r in n)
        u = sum(r["user_directed"] for r in n)
        e = sum(r["cites_earlier_decision"] for r in n)
        print(f"  {b:2s}: n={len(n):3d}  measurement {m:3d} ({100*m/len(n):3.0f}%)"
              f"  user-directed {u:3d} ({100*u/len(n):3.0f}%)"
              f"  cites earlier D {e:3d} ({100*e/len(n):3.0f}%)")
    print(f"wrote {out/'decisions.tsv'} and {out/'decision-timeline.tsv'}")


if __name__ == "__main__":
    main()
