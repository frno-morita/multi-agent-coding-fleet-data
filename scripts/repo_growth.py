#!/usr/bin/env python3
"""Measure how the study repository grew, day by day, from its git history.

For the last commit of each day (and the study-end commit itself) this counts the
lines of every tracked text file, grouped into the categories below, and the number
of ``#[test]`` functions in the Rust sources:

    analysis/repo-growth.tsv
        day, commit, commits_to_date, category, files, lines, rust_tests

Categories
----------
    rust_product   *.rs outside test code
    rust_test      *.rs under a tests/ directory, plus everything from a file's first
                   ``#[cfg(test)]`` line to its end (the repository keeps unit tests in
                   a trailing ``mod tests``; this is a convention, so the split is an
                   approximation, not a parse)
    web_ui         src/ and the shaders: *.ts, *.svelte, *.css, *.wgsl, *.html
    tooling        fleet tooling: scripts/*.sh, .opencode/, .github/
    planning       Markdown: plans, task briefs, session logs, protocol documents
Board data (.aurora/), lock files and configuration are left out.

Days are UTC unless ``--tz`` says otherwise. Counting uses ``git grep`` on each
commit's tree, so nothing is checked out and the working tree is not touched.

Usage
-----
    python3 scripts/repo_growth.py [--repo code/northern-lights] [--rev e032454]
"""

import argparse
import collections
import csv
import datetime
import pathlib
import subprocess
import sys
import zoneinfo

CATEGORIES = ["rust_product", "rust_test", "web_ui", "tooling", "planning"]
UI_SUFFIXES = (".ts", ".svelte", ".css", ".wgsl", ".html")


def git(repo, *args, check=True):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if check and done.returncode:
        sys.exit(f"git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout


def counts(repo, sha, pattern, *paths):
    """{path: number of lines matching pattern} at a commit (git grep -c)."""
    out = git(repo, "grep", "-c", "-I", "-e", pattern, sha, "--", *paths, check=False)
    result = {}
    for line in out.splitlines():
        path, number = line.split(":", 1)[1].rsplit(":", 1)  # <sha>:<path>:<count>
        result[path] = int(number)
    return result


def first_test_line(repo, sha):
    """{path: line number of the file's first #[cfg(test)]} for the Rust sources."""
    out = git(repo, "grep", "-n", "-I", "-e", r"^\s*#\[cfg(test)\]", sha, "--", "*.rs", check=False)
    first = {}
    for line in out.splitlines():
        _, path, number, _ = line.split(":", 3)
        first.setdefault(path, int(number))
    return first


def category(path):
    top = path.split("/", 1)[0]
    if path.endswith(".rs"):
        return "rust_test" if "/tests/" in f"/{path}" else "rust_product"
    if top == ".aurora":
        return None
    if top in ("scripts", ".opencode", ".github"):
        return "tooling"
    if path.endswith(".md"):
        return "planning"
    if path.endswith(UI_SUFFIXES) and top in ("src", "crate-wasm", "index.html", "perf.html"):
        return "web_ui"
    return None


def measure(repo, sha):
    """({category: [files, lines]}, number of #[test] functions) at a commit."""
    lines = counts(repo, sha, "", ".")
    cut = first_test_line(repo, sha)
    totals = collections.defaultdict(lambda: [0, 0])
    for path, n in lines.items():
        kind = category(path)
        if kind is None:
            continue
        totals[kind][0] += 1
        if kind == "rust_product" and path in cut:
            test_lines = n - cut[path] + 1
            totals["rust_test"][1] += test_lines
            n -= test_lines
        totals[kind][1] += n
    tests = sum(counts(repo, sha, r"^\s*#\[test\]", "*.rs").values())
    return totals, tests


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="code/northern-lights")
    ap.add_argument("--rev", default="e032454", help="commit at the end of the study window")
    ap.add_argument("--out", default="analysis")
    ap.add_argument("--tz", default="UTC", help="time zone for calendar days")
    args = ap.parse_args()

    repo, out = pathlib.Path(args.repo), pathlib.Path(args.out)
    if not (repo / ".git").exists():
        sys.exit(f"{repo} is not checked out -- run: git submodule update --init")

    # UTC needs no time-zone database, which a bare Windows Python does not have.
    tz = datetime.timezone.utc if args.tz == "UTC" else zoneinfo.ZoneInfo(args.tz)
    log = git(repo, "log", "--first-parent", "--reverse", "--format=%H %ct", args.rev)
    last_of_day, n_commits = {}, {}
    for i, line in enumerate(log.splitlines(), 1):
        sha, stamp = line.split()
        day = datetime.datetime.fromtimestamp(int(stamp), tz).date()
        last_of_day[day], n_commits[day] = sha, i

    out.mkdir(exist_ok=True)
    with (out / "repo-growth.tsv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["day", "commit", "commits_to_date", "category", "files", "lines", "rust_tests"])
        for day in sorted(last_of_day):
            totals, tests = measure(repo, last_of_day[day])
            for kind in CATEGORIES:
                files, lines = totals[kind]
                w.writerow([day.isoformat(), last_of_day[day][:8], n_commits[day], kind,
                            files, lines, tests])
            rust = totals["rust_product"][1] + totals["rust_test"][1]
            print(f"{day}  {last_of_day[day][:8]}  commits {n_commits[day]:4d}  "
                  f"rust {rust:7d} lines ({totals['rust_test'][1]:6d} test)  "
                  f"#[test] {tests:5d}")
    print(f"wrote {out / 'repo-growth.tsv'}")


if __name__ == "__main__":
    main()
