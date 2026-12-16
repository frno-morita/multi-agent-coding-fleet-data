#!/usr/bin/env python3
"""Line-of-code growth over the study window, at the last commit of each day.

For every calendar day of the study window (2026-08-05 .. 2026-08-19 inclusive,
15 dates) this takes the mainline as it stood at the end of that day, runs the
census of loc.py on it, and writes

    analysis/recount/loc-growth-by-day.tsv

with totals per component x role (lines, code lines, files, Rust #[test]
attributes), once over all languages and once over Rust alone. Every definition
of a line, a component, a role and a test is the one in loc.py's docstring.

Snapshot rule
-------------
The history is the first-parent history of --pin (by default the submodule
commit this paper repository pins, read from its gitlink: facd99fd, 16 Sep). It
contains no merge commits, and committer timestamps never decrease along it, so
"the mainline at the end of day D" is well defined: the last commit, in history
order, whose committer timestamp is earlier than 00:00 of D+1 in the bucketing
time zone. A day without commits (7 Aug) carries the previous day's snapshot
and shows commits_on_day = 0. The script checks both properties and stops if
either fails.

Committer date, not author date, decides the bucket: changes were rebased onto
the mainline before landing, so the committer date is when a change reached the
mainline and the author date is when it was first written, so author dates step
backwards along the history (the script prints how often). Column
rev_by_author_date gives the snapshot an author-date rule would pick (the last
commit in history order whose author timestamp is before the end of the day);
the script prints where that differs and by how many Rust lines, and on which
days the commit count would change under author dates (counting the commits up
to the study end only).

The script also prints the number of commits up to the study end in the whole
window and in the window without its first day (6..19 Aug), in both time zones,
for reconciling commit totals quoted elsewhere.

Time zones
----------
bucket = Europe/Stockholm is the primary series. Stockholm is on CEST in
August, a fixed UTC+02:00 offset, and that fixed offset is what is used (every
commit in the window also carries +0200). bucket = UTC repeats the series with
UTC day boundaries. Reference rows, bucket = reference:

    study-end      --rev  (default e0324546, 2026-08-19 23:11 +0200; the script
                   checks that it is the last commit of the last day in both
                   time zones and prints a NOTE where it is not)
    submodule-pin  --pin  (default: the gitlink, facd99fd)

Columns
-------
bucket, date, label        day row (label "day") or reference row
rev, committed             snapshot commit and its committer time in the bucket's
                           offset (+02:00 for Stockholm and reference, Z for UTC)
commits_on_day             commits whose committer time falls on the date
rev_by_author_date         snapshot under the author-date rule (day rows only)
language                   ALL (every file) or Rust (.rs files only)
component, role            as in loc.py; ALL = rolled up
files                      distinct paths (a Rust file with inline tests counts
                           once when role is ALL)
lines, code                physical lines and code lines, as in loc.py
rust_tests                 #[test] attributes outside comments and strings

Only combinations with at least one file are written.

Usage
-----
    python3 scripts/recount/growth.py [--repo code/northern-lights] [--rev e0324546]
                                      [--pin facd99fd] [--out analysis/recount]
                                      [--start 2026-08-05] [--end 2026-08-19]
"""

import argparse
import datetime as dt
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import loc  # noqa: E402

BUCKETS = [("Europe/Stockholm", dt.timezone(dt.timedelta(hours=2))), ("UTC", dt.timezone.utc)]
FIELDS = ["bucket", "date", "label", "rev", "committed", "commits_on_day", "rev_by_author_date",
          "language", "component", "role", "files", "lines", "code", "rust_tests"]


def pinned_commit(repo):
    """The commit the enclosing repository's gitlink records for repo, else repo's HEAD."""
    repo = pathlib.Path(repo)
    try:
        out = subprocess.run(
            ["git", "-C", str(repo.parent), "ls-tree", "HEAD", repo.name],
            capture_output=True, text=True, check=True,
        ).stdout.split()
        if len(out) >= 3 and out[1] == "commit":
            return out[2]
    except subprocess.CalledProcessError:
        pass
    return loc.git(repo, "rev-parse", "HEAD").strip()


def history(repo, tip):
    """[(sha, author_ts, committer_ts)] oldest first, first-parent."""
    out = loc.git(repo, "log", "--first-parent", "--reverse", "--format=%H %at %ct %P", tip)
    rows = []
    merges = 0
    for line in out.splitlines():
        parts = line.split()
        merges += len(parts) > 4
        rows.append((parts[0], int(parts[1]), int(parts[2])))
    if merges:
        sys.exit(f"{merges} merge commits on the first-parent history; the snapshot rule assumes none")
    if any(b[2] < a[2] for a, b in zip(rows, rows[1:])):
        sys.exit("committer timestamps decrease along the history; the snapshot rule assumes they do not")
    return rows


def last_before(hist, limit, field):
    """Last commit in history order whose timestamp (field 1=author, 2=committer) < limit."""
    best = None
    for row in hist:
        if row[field] < limit:
            best = row
    return best


def iso(ts, tz):
    return dt.datetime.fromtimestamp(ts, tz).isoformat().replace("+00:00", "Z")


def summarise(rows):
    """Long-format rollups for language ALL and Rust."""
    out = []
    for language, subset in (("ALL", rows), ("Rust", [r for r in rows if r["language"] == "Rust"])):
        for agg in loc.rollup(subset, dims=("component", "role")):
            if agg["files"]:
                out.append(dict(language=language, component=agg["component"], role=agg["role"],
                                files=agg["files"], lines=agg["lines"], code=agg["code"],
                                rust_tests=agg["rust_tests"]))
    return out


def pick(summary, language, component, role, field):
    for s in summary:
        if (s["language"], s["component"], s["role"]) == (language, component, role):
            return s[field]
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", default="code/northern-lights")
    ap.add_argument("--rev", default=loc.STUDY_END, help="study-end commit (reference row)")
    ap.add_argument("--pin", default=None, help="history tip and reference row (default: the gitlink)")
    ap.add_argument("--out", default="analysis/recount")
    ap.add_argument("--start", default="2026-08-05")
    ap.add_argument("--end", default="2026-08-19")
    args = ap.parse_args()

    repo, out = pathlib.Path(args.repo), pathlib.Path(args.out)
    if not (repo / ".git").exists():
        sys.exit(f"{repo} is not checked out -- run: git submodule update --init")
    loc.selftest()
    pin = loc.git(repo, "rev-parse", "--verify", (args.pin or pinned_commit(repo)) + "^{commit}").strip()
    study_end = loc.git(repo, "rev-parse", "--verify", args.rev + "^{commit}").strip()
    hist = history(repo, pin)
    if study_end not in {h[0] for h in hist}:
        sys.exit(f"{args.rev} is not on the first-parent history of {pin[:8]}")
    ts_of = {h[0]: h for h in hist}

    start = dt.date.fromisoformat(args.start)
    end = dt.date.fromisoformat(args.end)
    days = [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]

    cache = {}
    summaries = {}

    def summary_at(sha):
        if sha not in summaries:
            summaries[sha] = summarise(loc.census(repo, sha, reader, cache))
        return summaries[sha]

    table = []
    series = {}
    notes = []
    with loc.BlobReader(repo) as reader:
        for bucket, tz in BUCKETS:
            for day in days:
                lo = int(dt.datetime.combine(day, dt.time(), tz).timestamp())
                hi = int(dt.datetime.combine(day + dt.timedelta(days=1), dt.time(), tz).timestamp())
                snap = last_before(hist, hi, 2)
                by_author = last_before(hist, hi, 1)
                n_day = sum(1 for h in hist if lo <= h[2] < hi)
                head = dict(bucket=bucket, date=day.isoformat(), label="day",
                            rev=snap[0][:8] if snap else "", committed=iso(snap[2], tz) if snap else "",
                            commits_on_day=n_day, rev_by_author_date=by_author[0][:8] if by_author else "")
                summ = summary_at(snap[0]) if snap else []
                series[(bucket, day)] = (snap, by_author, n_day, summ)
                for s in summ:
                    table.append({**head, **s})
                if day == end and (not snap or snap[0] != study_end):
                    notes.append(f"NOTE: last commit of {end} ({bucket}) is "
                                 f"{snap[0][:8] if snap else 'none'}, not {study_end[:8]}")
        for label, sha in (("study-end", study_end), ("submodule-pin", pin)):
            tz = BUCKETS[0][1]
            when = ts_of[sha][2]
            head = dict(bucket="reference", date=dt.datetime.fromtimestamp(when, tz).date().isoformat(),
                        label=label, rev=sha[:8], committed=iso(when, tz), commits_on_day="",
                        rev_by_author_date="")
            for s in summary_at(sha):
                table.append({**head, **s})
        # author-date sensitivity: census the author-rule snapshots too
        sens = []
        for (bucket, day), (snap, by_author, _, summ) in sorted(series.items()):
            if snap and by_author and by_author[0] != snap[0]:
                alt = summary_at(by_author[0])
                d = pick(alt, "Rust", "ALL", "ALL", "lines") - pick(summ, "Rust", "ALL", "ALL", "lines")
                sens.append((bucket, day, snap[0][:8], by_author[0][:8], d))

    loc.write_tsv(out / "loc-growth-by-day.tsv", table, FIELDS)

    in_window = [h for h in hist if days[0] <= dt.datetime.fromtimestamp(h[2], BUCKETS[0][1]).date() <= end]
    to_end = hist[:[h[0] for h in hist].index(study_end) + 1]
    back = sum(1 for a, b in zip(to_end, to_end[1:]) if b[1] < a[1])
    print(f"history: {len(hist)} first-parent commits to pin {pin[:8]}, no merges, committer time monotone; "
          f"{len(in_window)} committed {start}..{end} (Stockholm); "
          f"author time steps backwards {back} times up to {study_end[:8]}")
    for n in notes:
        print(n)
    if not notes:
        print(f"study end {study_end[:8]} is the last commit of {end} in both Stockholm and UTC")

    # Commit totals under other window and date rules, for reconciling quoted figures.
    def day_bounds(day, tz):
        lo = int(dt.datetime.combine(day, dt.time(), tz).timestamp())
        return lo, int(dt.datetime.combine(day + dt.timedelta(days=1), dt.time(), tz).timestamp())

    def n_commits(rows, field, first, last, tz):
        lo, hi = day_bounds(first, tz)[0], day_bounds(last, tz)[1]
        return sum(1 for h in rows if lo <= h[field] < hi)

    for bucket, tz in BUCKETS:
        print(f"commits up to {study_end[:8]} by committer time ({bucket}): "
              f"{start}..{end} {n_commits(to_end, 2, start, end, tz)}, "
              f"{start + dt.timedelta(days=1)}..{end} "
              f"{n_commits(to_end, 2, start + dt.timedelta(days=1), end, tz)}")
    for bucket, tz in BUCKETS:
        moved = []
        for day in days:
            by_c = n_commits(to_end, 2, day, day, tz)
            by_a = n_commits(to_end, 1, day, day, tz)
            if by_a != by_c:
                moved.append(f"{day} {by_c}->{by_a}")
        print(f"commits per day by author time instead of committer time ({bucket}, commits up to "
              f"{study_end[:8]}): {', '.join(moved) if moved else 'same on every day'}")

    hdr = (f"{'date':10s} {'rev':8s} {'cmts':>4s} {'Rust':>8s} {'prod':>7s} {'test':>7s} {'ex':>6s}"
           f" {'prodcode':>8s} {'testcode':>8s} {'#test':>5s} {'kernel':>8s} {'wasm':>6s} {'service':>7s}"
           f" {'frontend':>8s} {'orch-code':>9s} {'files':>5s}")
    for bucket, _ in BUCKETS:
        print(f"\n{bucket} day ends (Rust lines by role; component columns are all languages):")
        print(hdr)
        for day in days:
            snap, _, n_day, s = series[(bucket, day)]
            print(f"{day.isoformat():10s} {snap[0][:8] if snap else '':8s} {n_day:4d}"
                  f" {pick(s, 'Rust', 'ALL', 'ALL', 'lines'):8,}"
                  f" {pick(s, 'Rust', 'ALL', 'production', 'lines'):7,}"
                  f" {pick(s, 'Rust', 'ALL', 'test', 'lines'):7,}"
                  f" {pick(s, 'Rust', 'ALL', 'example/bench', 'lines'):6,}"
                  f" {pick(s, 'Rust', 'ALL', 'production', 'code'):8,}"
                  f" {pick(s, 'Rust', 'ALL', 'test', 'code'):8,}"
                  f" {pick(s, 'Rust', 'ALL', 'ALL', 'rust_tests'):5,}"
                  f" {pick(s, 'ALL', 'kernel', 'ALL', 'lines'):8,}"
                  f" {pick(s, 'ALL', 'wasm', 'ALL', 'lines'):6,}"
                  f" {pick(s, 'ALL', 'service', 'ALL', 'lines'):7,}"
                  f" {pick(s, 'ALL', 'frontend', 'ALL', 'lines'):8,}"
                  f" {pick(s, 'ALL', 'orchestration-code', 'ALL', 'lines'):9,}"
                  f" {pick(s, 'ALL', 'ALL', 'ALL', 'files'):5,}")
    print("\nreference rows:")
    print(hdr)
    for label, sha in (("study-end", study_end), ("submodule-pin", pin)):
        s = summaries[sha]
        print(f"{label:10s} {sha[:8]:8s} {'':4s}"
              f" {pick(s, 'Rust', 'ALL', 'ALL', 'lines'):8,}"
              f" {pick(s, 'Rust', 'ALL', 'production', 'lines'):7,}"
              f" {pick(s, 'Rust', 'ALL', 'test', 'lines'):7,}"
              f" {pick(s, 'Rust', 'ALL', 'example/bench', 'lines'):6,}"
              f" {pick(s, 'Rust', 'ALL', 'production', 'code'):8,}"
              f" {pick(s, 'Rust', 'ALL', 'test', 'code'):8,}"
              f" {pick(s, 'Rust', 'ALL', 'ALL', 'rust_tests'):5,}"
              f" {pick(s, 'ALL', 'kernel', 'ALL', 'lines'):8,}"
              f" {pick(s, 'ALL', 'wasm', 'ALL', 'lines'):6,}"
              f" {pick(s, 'ALL', 'service', 'ALL', 'lines'):7,}"
              f" {pick(s, 'ALL', 'frontend', 'ALL', 'lines'):8,}"
              f" {pick(s, 'ALL', 'orchestration-code', 'ALL', 'lines'):9,}"
              f" {pick(s, 'ALL', 'ALL', 'ALL', 'files'):5,}")
    print("\nauthor-date rule instead of committer-date rule:")
    if not sens:
        print("  picks the same snapshot at every day end")
    for bucket, day, a, b, d in sens:
        print(f"  {bucket:16s} {day}  committer rule {a}  author rule {b}  Rust lines {d:+,}")
    print(f"\nwrote {out / 'loc-growth-by-day.tsv'} ({len(table)} rows, {len(summaries)} distinct snapshots)")


if __name__ == "__main__":
    main()
