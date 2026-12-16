#!/usr/bin/env python3
"""Activity ledger: what the study repository records, day by day.

Reads the git history of the study repository (a submodule of this one) and the
telemetry export stats-all.tsv, and writes three tables:

    analysis/recount/commits-by-day.tsv      commits and line churn per calendar day
    analysis/recount/completions-by-day.tsv  completion markers, tasks, ideas, sessions per day
    analysis/recount/activity-summary.tsv    one row per headline figure: value, definition, rule

Everything about the repository is read from git objects (never from a working
tree), so the tables can be rebuilt at any --rev. Output is sorted and carries no
timestamp of "now". Python 3.9 standard library only.

Privacy: the only personal data the tables carry are git author NAMES (%an; the
author e-mail is never read). As a guard, any e-mail-shaped string in an output
cell, column name or printed line is replaced by "<email removed>".

Definitions
-----------
Study window
    2026-08-05 .. 2026-08-19 inclusive (--start / --end): 15 calendar dates.

Time zones
    Every per-day count is given twice, in a `tz` column: UTC and Europe/Stockholm.
    Stockholm is computed with the EU summer-time rule (UTC+2 from 01:00 UTC on the
    last Sunday of March to 01:00 UTC on the last Sunday of October, UTC+1
    otherwise), implemented here so no tz database is needed. Inside the study
    window this is a fixed +02:00 (CEST) -- the offset the commits themselves carry.
    Every timestamp read (git dates, marker `finished:`, stats `started`/`ended`)
    must carry a UTC offset or "Z"; a timestamp without one stops the script with
    an error instead of being read in the host's local time zone.

Commit dates
    The primary date is the AUTHOR date (%aI, when the change was written). The
    COMMITTER date (%cI) differs when a commit is rebased or amended. So the effect
    of the choice is visible, these carry a committer-date twin: the commit count
    (column commits_by_committer_date in commits-by-day.tsv; summary rows
    commits_*_committer_*); every commit-dated column of completions-by-day.tsv
    (markers by first commit, tasks and ideas filed, tasks.d and ideas.d first
    adds: columns *_committer_date; summary rows *_committer_* and
    commit_dated_series_author_vs_committer_*); and the late-row and marker-lag
    counts (summary row commit_dated_lags_by_committer_date). Line churn, task
    commits, [WIP] snapshots and git-author counts per day are by author date only;
    the commits_author_day_ne_committer_day_* rows list the commits whose day would
    move. At e0324546 the committer dates never decrease along the history, so the
    earliest commit by committer date is also the topologically first one.

Commit
    Every commit reachable from --rev (`git rev-list <rev>`), merges included.
    Linearity is measured (merge count, first-parent length), not assumed.
    "Task commit": a commit whose subject starts with "<id>: " where <id> is a task
    id that appears on the board (see "Task filed"). "[WIP] snapshot": a commit
    whose subject starts with "[WIP]" -- the operator's batch commits before agents
    committed per task.

Lines and files (commits-by-day.tsv)
    From `git -c diff.algorithm=myers log -z --root -M -l0 --numstat` (the diff
    algorithm is pinned because a user's diff.algorithm, e.g. histogram, changes
    the insertion/deletion counts; NUL-separated, so paths are read
    verbatim with no C-quoting to undo): the root commit counts as all insertions;
    renames are detected at git's default 50% similarity with no rename limit
    (-l0) and are attributed to the new path. files_changed counts (commit, path)
    pairs; distinct_files counts distinct paths. Binary files show in --numstat as
    "-<TAB>-"; they are counted in binary_changes and add 0 lines.
    Merge commits contribute NO churn: `git log --numstat` prints no numstat for a
    merge, so lines written while resolving a merge are not counted. This is
    latent: there are 0 merges at e0324546 (summary row merge_commits).
    Area of a path (after any rename):
        rust      top-level directory whose name starts with "crate" (crate/,
                  crate-wasm/, crate-service/, later crate-render/), plus the root
                  Cargo.toml; lockfiles excluded
        web       src/ (TypeScript / Svelte / CSS front end)
        scripts   scripts/ (task.sh and the rest of the orchestration shell)
        aurora    .aurora/ (board fragments, done markers, ideas, stats rows, ...)
        plan      PLAN.md, PLAN.d/, SESSIONS.md, SESSIONS.d/
        other     everything else, including every lockfile (Cargo.lock,
                  pnpm-lock.yaml, package-lock.json, yarn.lock), top-level docs, config

Completion marker
    A file .aurora/done/<TASK> in the tree at --rev; .gitkeep is excluded. Each
    holds "owner: <identity>" and "finished: <ISO-8601 UTC>". Counted per day
    (a) by its `finished:` timestamp, and (b) by the date of the commit in which
    the file first entered git (`git log --no-renames --diff-filter=A`).
    A completion is ANY marker, whatever it records. Two flags change what a
    marker means, and both are counted (columns markers_forced_by_finished and
    markers_superseded_by_finished; summary row completion_markers_by_close_kind):
        forced: yes      written by `task.sh done --force`. `forced_failure:` names
                         the failing leg; when it reads `none`, the gate ran and
                         passed and --force was used for another reason (at
                         e0324546, TOOL-206 and TOOL-211: closed as satisfied by
                         TOOL-203). The summary splits forced closes into
                         "gate failed" and "forced_failure: none"
        superseded: yes  closed as superseded by another task (`superseded_by:`).
                         No script at e0324546 writes this flag; the one such marker
                         (TOOL-301) was written outside `done` and its reason says no
                         gate was run
    A marker with neither flag is what `task.sh done` writes after its gate passes
    (the gate's legs changed over the window, and some legs report SKIPPED when a
    toolchain is missing). Git cannot show that every such file was written by
    `done` rather than by hand, so the table calls them "unflagged", not "gated".

Agent identity
    The `owner:` of a completion marker. "Issued" identities match
    <name>.<YYYYMMDD>-<HHMMSS>-<3 hex> (minted per session); everything else is
    "bare" -- earlier self-declared names, and any malformed issued-like string
    (e.g. corona.20260815-autostart). Distinct identities are counted as distinct
    full strings and as distinct <name> stems (text before the first ".").
    Placeholder owners name no agent and are reported separately; every identity
    count is given with and without them. A placeholder is an owner string that
    is empty, "unknown" (task.sh done's fallback when the task was not claimed),
    or the agent harness's name "opencode" / "opencode-<suffix>" with no issued
    suffix (PLACEHOLDER).
    Git author names are NOT agent identities: they are the git config of the
    machine that committed.

Task filed
    The date of the earliest commit in which the task id appears on the board: as
    a row of .aurora/tasks.tsv (the board until migration S2, 10 Aug) or as a file
    .aurora/tasks.d/<id>.tsv (after it); comment lines ("#...") are not rows. The
    tasks.d first-add date is also reported on its own (tasks_added_tasksd); it
    places every task filed before migration S2 on the migration day.
    tasks.d/README.md is excluded.

Idea filed
    Same rule over .aurora/ideas.tsv (live queue until migration S2),
    .aurora/ideas-archive.tsv (frozen 8 Aug, D42) and .aurora/ideas.d/<id>.tsv;
    only ids of the form IDEA-<n> count; ideas.d/README.md is excluded.

Idea-number gap
    A number n below the highest filed IDEA number with no IDEA-<n> row in any
    committed idea file. The board records a number it deliberately leaves unused
    with a comment line "# lint-waive: idea-gap IDEA-<n> -- <reason>" -- inside
    the board file ideas.tsv before migration S2 and in .aurora/waivers after it;
    all of WAIVER_FILES (the two board TSVs, the archive and .aurora/waivers) are
    scanned at every commit that touched them. Each gap is classified by whether such
    a line is present in those files at --rev, present only in earlier commits of
    them (a waiver dropped later, e.g. 0c214b88 dropped IDEA-212/220/222 as
    redundant to burn records), or absent from every commit up to --rev. Burn
    and mint records are refs on the board remote (refs/aurora/ids/*, D73), not
    files in any commit; they are not read here, so "no waiver line" does not
    mean "no record anywhere".

Session row
    A file .aurora/stats.d/<session>.tsv at --rev (key<TAB>value lines), or a data
    row of stats-all.tsv (export of every row through 17 Sep, kept in this repo).
    A session's day is the day of its `started` timestamp ("Time base is started,
    never claimed_at", analysis summary II-2).

Backfilled session row
    A row whose stats.d file first entered git in the telemetry commit -- the
    earliest commit that adds any stats.d file (368674ed, 11 Aug 07:54 CEST,
    "migration T: session telemetry (D76) -- stats rows from the opencode DB, 166
    sessions backfilled"). stats-all.tsv has no backfill column, so the flag is
    joined in by session id. `cut_at` cannot serve as the marker: `stats --update`
    rewrites it (e.g. on 14 Aug 534316d7 rewrote cut_at in 291 existing rows and
    added 17 new rows). Cross-checks are reported: rows whose session started
    before the telemetry commit, and rows whose file first entered git more than
    24 h (and more than 1 h) after the session ended -- the latter include rows
    written after the fact by later commits, not only by the telemetry commit.

Usage
-----
    python3 scripts/recount/activity.py [--repo code/northern-lights] [--rev e0324546]
        [--stats stats-all.tsv] [--out analysis/recount]
        [--start 2026-08-05] [--end 2026-08-19] [--d41 0ade3f6b]
"""

import argparse
import collections
import datetime as dt
import pathlib
import re
import statistics
import subprocess
import sys

TZS = ("UTC", "Europe/Stockholm")
SPECIAL = {".gitkeep", "README.md"}
LOCKFILES = {"Cargo.lock", "pnpm-lock.yaml", "package-lock.json", "yarn.lock"}
AREAS = ("rust", "web", "scripts", "aurora", "plan", "other")
TASK_BOARD_FILES = (".aurora/tasks.tsv",)
IDEA_BOARD_FILES = (".aurora/ideas.tsv", ".aurora/ideas-archive.tsv")
WAIVER_FILES = (".aurora/tasks.tsv", ".aurora/ideas.tsv", ".aurora/ideas-archive.tsv", ".aurora/waivers")
TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-]*$")
IDEA_ID = re.compile(r"^IDEA-\d+$")
GAP_WAIVER = re.compile(r"^#\s*lint-waive:\s*idea-gap\s+(IDEA-\d+)(?!\d)")
ISSUED = re.compile(r"^[a-z][a-z0-9-]*\.\d{8}-\d{6}-[0-9a-f]{3}$")
PLACEHOLDER = re.compile(r"^(|unknown|opencode(-[A-Za-z0-9]+)?)$")
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")
LATE_HOURS = (24, 1)
RS, US = "\x1e", "\x1f"

# Figures under reconciliation, as printed in an earlier draft and as
# recomputed in a second count. Used only in check:* rows.
DRAFT = {
    "commits": 687,
    "commits_per_day_range": (13, 42),
    "d41_completions": [19, 13, 25, 5],
    "sessions": 583,
}
SECOND_COUNT = {
    "commits_per_day_utc": [4, 5, 0, 61, 43, 11, 94, 44, 59, 66, 97, 88, 56, 53, 10],
    "markers_per_day_utc": [18, 13, 29, 54, 27, 1, 63, 29, 40, 42, 82, 42, 40, 41, 7],
    "backfilled": 166,
}


def scrub(text):
    """Replace anything shaped like an e-mail address (privacy guard on all output)."""
    return EMAIL.sub("<email removed>", str(text))


# --------------------------------------------------------------------------- git

def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout


def blobs(repo, specs):
    """Contents of many "<rev>:<path>" objects via one `git cat-file --batch`."""
    if not specs:
        return {}
    raw = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        input="".join(s + "\n" for s in specs).encode(), capture_output=True, check=True,
    ).stdout
    out, pos = {}, 0
    for spec in specs:
        nl = raw.index(b"\n", pos)
        header = raw[pos:nl].decode()
        if header.endswith(" missing"):
            out[spec], pos = None, nl + 1
            continue
        size = int(header.split()[2])
        out[spec] = raw[nl + 1:nl + 1 + size].decode("utf-8", "replace")
        pos = nl + 1 + size + 1
    return out


def ls(repo, rev, prefix, keep_special=False):
    names = git(repo, "ls-tree", "-r", "--name-only", rev, "--", prefix).splitlines()
    return sorted(p for p in names if keep_special or base(p) not in SPECIAL)


def base(path):
    return path.rsplit("/", 1)[-1]


def adds(repo, rev, pathspec, *extra):
    """{path: (sha, author_dt, subject, committer_dt)} for the first commit that adds each path."""
    log = git(repo, "log", "--reverse", "--no-renames", "--diff-filter=A", *extra,
              f"--format={RS}%H{US}%aI{US}%cI{US}%s", "--name-only", rev, "--", pathspec)
    first = {}
    for chunk in log.split(RS)[1:]:
        head, *paths = chunk.split("\n")
        sha, when, cwhen, subject = head.split(US, 3)
        for p in paths:
            if p.strip():
                first.setdefault(p, (sha, utc(when), subject, utc(cwhen)))
    return first


def deletions(repo, rev, pathspec):
    log = git(repo, "log", "--no-renames", "--diff-filter=D", "--format=", "--name-only",
              rev, "--", pathspec)
    return sorted(p for p in log.splitlines() if p.strip())


_VERSIONS = {}


def versions(repo, rev, path):
    """[(sha, author_dt, committer_dt, text or None)] for every commit touching path, oldest first."""
    key = (str(repo), rev, path)
    if key not in _VERSIONS:
        log = git(repo, "log", "--reverse", f"--format=%H{US}%aI{US}%cI", rev, "--", path)
        rows = [(s, utc(a), utc(c)) for s, a, c in (l.split(US) for l in log.splitlines() if l)]
        texts = blobs(repo, [f"{s}:{path}" for s, _, _ in rows])
        _VERSIONS[key] = [(s, a, c, texts[f"{s}:{path}"]) for s, a, c in rows]
    return _VERSIONS[key]


# -------------------------------------------------------------------------- time

def utc(stamp):
    t = dt.datetime.fromisoformat(stamp.strip().replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError(f"timestamp without a UTC offset: {stamp.strip()!r} "
                         "(refusing to read it in the host's local time zone)")
    return t.astimezone(dt.timezone.utc)


def _last_sunday(year, month):
    d = dt.date(year, month, 31)
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def stockholm_offset(t):
    start = dt.datetime.combine(_last_sunday(t.year, 3), dt.time(1), dt.timezone.utc)
    end = dt.datetime.combine(_last_sunday(t.year, 10), dt.time(1), dt.timezone.utc)
    return 2 if start <= t < end else 1


def day(t, tz):
    if tz == "UTC":
        return t.date().isoformat()
    return (t + dt.timedelta(hours=stockholm_offset(t))).date().isoformat()


def date_range(first, last):
    d, out = dt.date.fromisoformat(first), []
    while d.isoformat() <= last:
        out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def both(t):
    off = stockholm_offset(t)
    return f"{iso(t)} ({(t + dt.timedelta(hours=off)).strftime('%Y-%m-%d %H:%M:%S')} +0{off}00)"


def short(tz):
    return "utc" if tz == "UTC" else "stockholm"


# ----------------------------------------------------------------------- commits

def area(path):
    top = path.split("/", 1)[0]
    if base(path) in LOCKFILES:
        return "other"
    if top.startswith("crate") or path == "Cargo.toml":
        return "rust"
    if top == "src":
        return "web"
    if top == "scripts":
        return "scripts"
    if top == ".aurora":
        return "aurora"
    if top in ("PLAN.md", "PLAN.d", "SESSIONS.md", "SESSIONS.d"):
        return "plan"
    return "other"


def numstat_z(body):
    """[(ins, dels, new_path, binary)] from the NUL-separated --numstat body of one commit.

    A plain record is "<ins>\\t<dels>\\t<path>\\0"; a rename or copy is
    "<ins>\\t<dels>\\t\\0<old path>\\0<new path>\\0". Paths are verbatim (no C-quoting)."""
    if body.startswith(b"\n"):
        body = body[1:]
    toks, files, i = body.split(b"\x00"), [], 0
    while i < len(toks):
        tok = toks[i]
        if not tok.strip(b"\n"):
            i += 1
            continue
        ins, dels, path = tok.lstrip(b"\n").split(b"\t", 2)
        if path == b"":
            path, i = toks[i + 2], i + 3
        else:
            i += 1
        binary = ins == b"-"
        files.append((0 if binary else int(ins), 0 if binary else int(dels),
                      path.decode("utf-8", "surrogateescape"), binary))
    return files


def commits(repo, rev):
    """Commits reachable from rev, oldest first (git's reverse topological order)."""
    fmt = RS + US.join(["%H", "%P", "%an", "%aI", "%cI", "%s"])
    raw = subprocess.run(
        ["git", "-C", str(repo), "-c", "diff.algorithm=myers", "log", "-z", "--reverse", "--root", "-M", "-l0", "--numstat",
         f"--format={fmt}", rev], capture_output=True, check=True).stdout
    out = []
    for chunk in raw.split(RS.encode())[1:]:
        head, _, body = chunk.partition(b"\x00")
        sha, parents, author, a, c, subject = head.decode("utf-8", "replace").split(US)
        out.append({"sha": sha, "parents": parents.split(), "author": author,
                    "adate": utc(a), "cdate": utc(c), "subject": subject, "files": numstat_z(body)})
    return out


def all_ref_commits(repo):
    log = git(repo, "log", "--all", f"--format=%H{US}%aI{US}%cI")
    return [(s, utc(a), utc(c)) for s, a, c in (l.split(US) for l in log.splitlines() if l)]


# ------------------------------------------------------------------------- board

def ids_in(text, pattern):
    out = []
    for line in (text or "").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        rid = line.split("\t", 1)[0].strip()
        if pattern.match(rid):
            out.append(rid)
    return out


def gap_waivers_in(text):
    return {m.group(1) for m in (GAP_WAIVER.match(l) for l in (text or "").splitlines()) if m}


def first_on_board(repo, rev, board_files, fragment_dir, pattern):
    """Earliest appearance of each id on the board.

    Returns ({id: (author_dt, sha, source)}, {id: (committer_dt, sha, source)},
    {fragment path: add info}); the two dicts hold the earliest appearance by
    author date and by committer date respectively."""
    seen = {"a": {}, "c": {}}

    def offer(rid, adate, cdate, sha, source):
        for k, when in (("a", adate), ("c", cdate)):
            if rid not in seen[k] or when < seen[k][rid][0]:
                seen[k][rid] = (when, sha, source)

    for path in board_files:
        for sha, adate, cdate, text in versions(repo, rev, path):
            for rid in ids_in(text, pattern):
                offer(rid, adate, cdate, sha, path)
    frags = {p: v for p, v in adds(repo, rev, fragment_dir).items()
             if base(p) not in SPECIAL and p.endswith(".tsv")}
    for path, (sha, adate, _, cdate) in frags.items():
        rid = base(path)[:-4]
        if pattern.match(rid):
            offer(rid, adate, cdate, sha, fragment_dir)
    return seen["a"], seen["c"], frags


# ------------------------------------------------------------------- key/values

def kv(text):
    """key<TAB>value (stats rows) or key: value (done markers), one per line."""
    out = {}
    for line in (text or "").splitlines():
        if "\t" in line:
            k, v = line.split("\t", 1)
        elif ":" in line:
            k, v = line.split(":", 1)
        else:
            continue
        out[k.strip()] = v.strip()
    return out


def markers_at(repo, rev):
    """{task id: {"owner", "finished", "forced", "superseded", "flag_other"}} for .aurora/done/* at rev."""
    paths = ls(repo, rev, ".aurora/done/")
    texts = blobs(repo, [f"{rev}:{p}" for p in paths])
    out = {}
    for p in paths:
        m = kv(texts[f"{rev}:{p}"])
        out[base(p)] = {"owner": m.get("owner", ""),
                        "finished": utc(m["finished"]) if m.get("finished") else None,
                        "forced": m.get("forced") == "yes",
                        "forced_failure": m.get("forced_failure", ""),
                        "superseded": m.get("superseded") == "yes",
                        "flag_other": sum(1 for k in ("forced", "superseded") if k in m and m[k] != "yes")}
    return out


def stats_all(path):
    lines = pathlib.Path(path).read_text(encoding="utf-8").split("\n")
    header = lines[0].split("\t")
    raw = [l.split("\t") for l in lines[1:] if l.strip()]
    bad = sum(1 for r in raw if len(r) != len(header))
    return header, [dict(zip(header, r)) for r in raw], bad, lines[-1] == ""


def tsv_out(path, rows, fields=None):
    """Plain TSV: no quoting; tabs and newlines inside a value become spaces; e-mails scrubbed."""
    fields = fields or list(rows[0])

    def cell(v):
        return scrub(str(v).replace("\t", " ").replace("\r", " ").replace("\n", " "))

    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\t".join(cell(f) for f in fields) + "\n")
        for r in rows:
            fh.write("\t".join(cell(r[f]) for f in fields) + "\n")


def joined(xs):
    return ",".join(str(x) for x in xs)


def med(xs):
    return f"{statistics.median(xs):g}"


# -------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Per-day activity ledger of the study repository.")
    ap.add_argument("--repo", default="code/northern-lights")
    ap.add_argument("--rev", default="e0324546", help="commit at the end of the study window")
    ap.add_argument("--stats", default="stats-all.tsv", help="telemetry export (all rows)")
    ap.add_argument("--out", default="analysis/recount")
    ap.add_argument("--start", default="2026-08-05")
    ap.add_argument("--end", default="2026-08-19")
    ap.add_argument("--d41", default="0ade3f6b",
                    help="commit that recorded decision D41 (analysis/decisions.tsv)")
    args = ap.parse_args()

    repo, out = pathlib.Path(args.repo), pathlib.Path(args.out)
    if not (repo / ".git").exists():
        sys.exit(f"{repo} is not checked out -- run: git submodule update --init")
    rev = git(repo, "rev-parse", "--verify", f"{args.rev}^{{commit}}").strip()
    lo, hi = args.start, args.end
    window = date_range(lo, hi)

    def in_win(d):
        return lo <= d <= hi

    summary = []

    def fig(figure, value, definition, rule):
        summary.append({"figure": scrub(figure), "value": scrub(value), "definition": scrub(definition),
                        "rule": scrub(rule)})

    # =============================================================== commits
    cs = commits(repo, rev)                      # oldest first, linear order if linear
    reach = {c["sha"] for c in cs}
    authors = sorted({c["author"] for c in cs})
    merges = sum(1 for c in cs if len(c["parents"]) > 1)
    first_parent = int(git(repo, "rev-list", "--count", "--first-parent", rev))
    first = min(cs, key=lambda c: (c["adate"], c["sha"]))
    head = next(c for c in cs if c["sha"] == rev)

    # board first: task ids are needed to recognise task commits
    tasks, tasks_c, tfrag = first_on_board(repo, rev, TASK_BOARD_FILES, ".aurora/tasks.d/", TASK_ID)
    ideas, ideas_c, ifrag = first_on_board(repo, rev, IDEA_BOARD_FILES, ".aurora/ideas.d/", IDEA_ID)
    for c in cs:
        m = re.match(r"^([^\s:]+): ", c["subject"])
        c["task"] = m.group(1) if m and m.group(1) in tasks else None

    def agg(tz, group, label, flag, committer_count):
        group = sorted(group, key=lambda c: (c["adate"], c["sha"]))
        fs = [f for c in group for f in c["files"]]
        r = {"tz": tz, "date": label, "in_window": flag,
             "commits": len(group),
             "non_merge": sum(1 for c in group if len(c["parents"]) <= 1),
             "merges": sum(1 for c in group if len(c["parents"]) > 1),
             "commits_by_committer_date": committer_count,
             "task_commits": sum(1 for c in group if c["task"]),
             "wip_snapshots": sum(1 for c in group if c["subject"].startswith("[WIP]"))}
        for a in authors:
            r[f"author:{a}"] = sum(1 for c in group if c["author"] == a)
        r.update({"files_changed": len(fs), "distinct_files": len({f[2] for f in fs}),
                  "insertions": sum(f[0] for f in fs), "deletions": sum(f[1] for f in fs),
                  "binary_changes": sum(1 for f in fs if f[3])})
        for ar in AREAS:
            r[f"ins_{ar}"] = sum(f[0] for f in fs if area(f[2]) == ar)
            r[f"del_{ar}"] = sum(f[1] for f in fs if area(f[2]) == ar)
        r["first_commit"] = group[0]["sha"][:8] if group else "-"
        r["last_commit"] = group[-1]["sha"][:8] if group else "-"
        return r

    table = []
    for tz in TZS:
        days_seen = [day(c["adate"], tz) for c in cs]
        span = date_range(min(days_seen), max([hi] + days_seen))
        by_a = collections.defaultdict(list)
        by_c = collections.Counter()
        for c in cs:
            by_a[day(c["adate"], tz)].append(c)
            by_c[day(c["cdate"], tz)] += 1
        for d in span:
            table.append(agg(tz, by_a.get(d, []), d, int(in_win(d)), by_c.get(d, 0)))
        table.append(agg(tz, [c for d in window for c in by_a.get(d, [])], f"TOTAL {lo}..{hi}", 1,
                         sum(by_c.get(d, 0) for d in window)))
    out.mkdir(parents=True, exist_ok=True)
    tsv_out(out / "commits-by-day.tsv", table)

    def cseries(tz, key):
        return [r[key] for r in table if r["tz"] == tz and r["date"] in window]

    def ctotal(tz, key):
        return next(r[key] for r in table if r["tz"] == tz and r["date"].startswith("TOTAL"))

    fig("first_commit", f"{first['sha'][:8]} {both(first['adate'])}",
        "earliest commit reachable from --rev, by author date", "git log <rev>")
    fig("rev_commit", f"{rev[:8]} author {both(head['adate'])}; committer {iso(head['cdate'])}",
        "the commit every table is computed at (--rev)", "git rev-parse --verify <rev>^{commit}")
    fig("commits_reachable_from_rev", len(cs), "all commits reachable from --rev, merges included",
        "git rev-list --count <rev>")
    fig("merge_commits", merges, "reachable commits with more than one parent; a merge adds no "
        "churn to the line counts (git log --numstat prints none for merges)",
        "git rev-list --count --merges <rev>")
    fig("first_parent_commits", first_parent,
        "length of the first-parent chain from --rev to the root", "git rev-list --count --first-parent <rev>")
    fig("history_linear", "yes" if merges == 0 and first_parent == len(cs) else "no",
        "no merges, and the first-parent chain covers every reachable commit",
        "merge_commits == 0 and first_parent_commits == commits_reachable_from_rev")
    for basis, key in (("author", "adate"), ("committer", "cdate")):
        for tz in TZS:
            fig(f"commits_in_window_{basis}_{short(tz)}", sum(1 for c in cs if in_win(day(c[key], tz))),
                f"commits reachable from --rev whose {basis} date falls on {lo}..{hi} in {tz}",
                f"git log --format=%{basis[0]}I <rev>; bucket by {tz} calendar day")
    late_lo = window[1] if len(window) > 1 else lo
    fig("commits_in_window_without_first_day", "; ".join(
        f"{basis}/{tz} {sum(1 for c in cs if late_lo <= day(c[key], tz) <= hi)}"
        for basis, key in (("author", "adate"), ("committer", "cdate")) for tz in TZS),
        f"commits reachable from --rev dated {late_lo}..{hi}, under each date basis and time zone; "
        f"one candidate explanation of the draft's {DRAFT['commits']} (a window that starts one day "
        "later); the draft does not say which window it used",
        f"bucket by calendar day, {late_lo}..{hi}")
    for tz in TZS:
        fig(f"commits_per_day_author_{short(tz)}", joined(cseries(tz, "commits")),
            f"commits per {tz} day {lo}..{hi}, by author date", "commits-by-day.tsv column commits")
        fig(f"commits_per_day_committer_{short(tz)}", joined(cseries(tz, "commits_by_committer_date")),
            f"commits per {tz} day {lo}..{hi}, by committer date",
            "commits-by-day.tsv column commits_by_committer_date")
        rest = cseries(tz, "commits")[1:]
        fig(f"commits_per_day_range_after_first_day_{short(tz)}",
            f"{min(rest)}..{max(rest)}; median {med(rest)}",
            f"min..max and median of commits per {tz} day (author date) over the {len(rest)} days "
            f"after the first window day (the first day is partial: the first commit is at "
            f"{both(first['adate'])})", "commits_per_day")
    for tz in TZS:
        odd = [c for c in cs if day(c["adate"], tz) != day(c["cdate"], tz)]
        fig(f"commits_author_day_ne_committer_day_{short(tz)}",
            f"{len(odd)} (" + "; ".join(f"{c['sha'][:8]} author {iso(c['adate'])} committer "
                                        f"{iso(c['cdate'])}" for c in odd) + ")",
            f"reachable commits whose author and committer dates fall on different {tz} days",
            "day(%aI) != day(%cI)")
    wip = [c for c in cs if c["subject"].startswith("[WIP]")]
    fig("wip_snapshot_commits", f"{len(wip)}; last {wip[-1]['sha'][:8]} {both(wip[-1]['adate'])}" if wip else 0,
        "commits whose subject starts with \"[WIP]\": operator batch snapshots that carry many "
        "agents' work at once", "subject prefix")
    first_task = next((c for c in cs if c["task"]), None)
    if first_task:
        fig("first_task_commit", f"{first_task['sha'][:8]} {both(first_task['adate'])} \"{first_task['subject'][:60]}\"",
            "earliest commit whose subject starts with \"<board task id>: \" -- from here on agents "
            "commit per task; before it, commits per day count operator snapshots", "subject regex")
    fig("task_commits_in_window", f"{ctotal('UTC', 'task_commits')}; distinct task ids "
        f"{len({c['task'] for c in cs if c['task'] and in_win(day(c['adate'], 'UTC'))})}",
        "window commits (UTC author date) whose subject starts with a board task id", "subject regex")
    for a in authors:
        fig(f"commits_in_window_author:{a}", ctotal("UTC", f"author:{a}"),
            "window commits (UTC author date) by git author name -- the git identity of the "
            "committing machine, not an agent", "git log --format=%an")
    tot = next(r for r in table if r["tz"] == "UTC" and r["date"].startswith("TOTAL"))
    fig("insertions_deletions_in_window", f"+{tot['insertions']} -{tot['deletions']}; "
        f"{tot['files_changed']} file changes, {tot['distinct_files']} distinct paths, "
        f"{tot['binary_changes']} binary",
        "sum of --numstat over window commits (UTC author date), all paths, root commit included, "
        "merge commits contribute nothing; churn, not size", "git log -z --root -M -l0 --numstat")
    fig("insertions_in_window_by_area", "; ".join(f"{a}={tot['ins_' + a]}" for a in AREAS),
        "window insertions by path area (areas defined in the script docstring)", "area(path)")
    fig("deletions_in_window_by_area", "; ".join(f"{a}={tot['del_' + a]}" for a in AREAS),
        "window deletions by path area", "area(path)")

    every = all_ref_commits(repo)
    for basis, idx in (("author", 1), ("committer", 2)):
        for tz in TZS:
            cand = [c for c in every if day(c[idx], tz) <= hi]
            end = max(cand, key=lambda c: (c[idx], c[0]))
            stray = sum(1 for c in every if c[0] not in reach and day(c[idx], tz) <= hi)
            fig(f"study_end_commit_{basis}_{short(tz)}",
                f"{end[0][:8]} {iso(end[idx])}; same as --rev: {'yes' if end[0] == rev else 'no'}; "
                f"commits not reachable from --rev dated <= {hi}: {stray}",
                f"latest commit on any local ref whose {basis} date falls on or before {hi} in {tz}",
                "git log --all; max date with day <= --end")
    later = sorted((c for c in every if c[0] not in reach), key=lambda c: (c[1], c[0]))
    if later:
        fig("next_commit_after_rev", f"{later[0][0][:8]} {both(later[0][1])}",
            "earliest-authored commit on any local ref that is not reachable from --rev", "git log --all")
    fig("commits_in_window_on_any_ref",
        f"{sum(1 for c in every if in_win(day(c[1], 'UTC')))}; not reachable from --rev: "
        f"{sum(1 for c in every if in_win(day(c[1], 'UTC')) and c[0] not in reach)}",
        "commits on any local ref (branches, remotes, tags) with UTC author date in the window",
        "git log --all")
    for ref in git(repo, "for-each-ref", "--format=%(refname)").split():
        n = int(git(repo, "rev-list", "--count", ref))
        anc = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", rev, ref]).returncode == 0
        fig(f"ref:{ref}", f"{n} commits; contains --rev: {'yes' if anc else 'no'}",
            "commits reachable from this ref in the local submodule clone (clone-dependent: refs move)",
            "git rev-list --count <ref>; git merge-base --is-ancestor <rev> <ref>")

    # =========================================================== done markers
    markers = markers_at(repo, rev)
    mpaths = ls(repo, rev, ".aurora/done/")
    madd = adds(repo, rev, ".aurora/done/")
    special_done = [p for p in ls(repo, rev, ".aurora/done/", keep_special=True) if base(p) in SPECIAL]

    # ================================================================ stats
    spaths = [p for p in ls(repo, rev, ".aurora/stats.d/") if p.endswith(".tsv")]
    stext = blobs(repo, [f"{rev}:{p}" for p in spaths])
    sadd = adds(repo, rev, ".aurora/stats.d/")
    telemetry = min(sadd.values(), key=lambda v: (v[1], v[0])) if sadd else None
    srows = {}
    for p in spaths:
        r = kv(stext[f"{rev}:{p}"])
        sha, when, subject, cwhen = sadd[p]
        ended = utc(r["ended"]) if r.get("ended", "-") != "-" else None
        srows[r.get("session") or base(p)[:-4]] = {
            "started": utc(r["started"]) if r.get("started", "-") != "-" else None,
            "added_sha": sha, "added": when, "subject": subject,
            "backfill": bool(telemetry) and sha == telemetry[0],
            "lag_h": (when - ended).total_seconds() / 3600 if ended else None,
            "lag_h_c": (cwhen - ended).total_seconds() / 3600 if ended else None,
        }
    header, allrows, bad, final_nl = stats_all(args.stats)
    for r in allrows:
        r["_started"] = utc(r["started"])
        j = srows.get(r["session"])
        r["_at_rev"] = j is not None
        r["_backfill"] = bool(j and j["backfill"])

    # ================================================== completions-by-day.tsv
    dated = (("markers_by_first_commit", [madd[p] for p in mpaths], 1, 3),
             ("tasks_filed_board", list(tasks.values()), 0, None),
             ("tasks_added_tasksd", list(tfrag.values()), 1, 3),
             ("ideas_filed_board", list(ideas.values()), 0, None),
             ("ideas_added_ideasd", list(ifrag.values()), 1, 3))
    by_committer = {"tasks_filed_board": tasks_c, "ideas_filed_board": ideas_c}
    keys = ["markers_by_finished", "markers_by_first_commit", "tasks_filed_board",
            "tasks_added_tasksd", "ideas_filed_board", "ideas_added_ideasd",
            "sessions_statsd_at_rev", "sessions_stats_all", "sessions_stats_all_backfilled",
            "markers_forced_by_finished", "markers_superseded_by_finished"]
    keys += [f"{k}_committer_date" for k, *_ in dated]
    crow = []
    for tz in TZS:
        days_seen = [day(c["adate"], tz) for c in cs]
        span = date_range(min(days_seen), max([hi] + days_seen))
        cnt = collections.defaultdict(collections.Counter)
        for m in markers.values():
            if m["finished"]:
                d = day(m["finished"], tz)
                cnt["markers_by_finished"][d] += 1
                cnt["markers_forced_by_finished"][d] += m["forced"]
                cnt["markers_superseded_by_finished"][d] += m["superseded"]
        for k, items, ai, ci in dated:
            for v in items:
                cnt[k][day(v[ai], tz)] += 1
            cvals = [v[ci] for v in items] if ci is not None else [v[0] for v in by_committer[k].values()]
            for when in cvals:
                cnt[f"{k}_committer_date"][day(when, tz)] += 1
        for s in srows.values():
            if s["started"]:
                cnt["sessions_statsd_at_rev"][day(s["started"], tz)] += 1
        for r in allrows:
            cnt["sessions_stats_all"][day(r["_started"], tz)] += 1
            if r["_backfill"]:
                cnt["sessions_stats_all_backfilled"][day(r["_started"], tz)] += 1
        for d in span:
            crow.append({"tz": tz, "date": d, "in_window": int(in_win(d)), **{k: cnt[k][d] for k in keys}})
        crow.append({"tz": tz, "date": f"TOTAL {lo}..{hi}", "in_window": 1,
                     **{k: sum(cnt[k][d] for d in window) for k in keys}})
    tsv_out(out / "completions-by-day.tsv", crow)

    def mseries(tz, key):
        return [r[key] for r in crow if r["tz"] == tz and r["date"] in window]

    def mtotal(tz, key):
        return next(r[key] for r in crow if r["tz"] == tz and r["date"].startswith("TOTAL"))

    fig("completion_markers_at_rev", len(markers),
        f".aurora/done/* at --rev, excluding {len(special_done)} special file(s) "
        f"({', '.join(base(p) for p in special_done) or '-'}); every marker counts as a completion, "
        "forced and superseded closes included (see completion_markers_by_close_kind)",
        "git ls-tree -r <rev> -- .aurora/done/")
    forced = sorted(k for k, m in markers.items() if m["forced"])
    supers = sorted(k for k, m in markers.items() if m["superseded"])
    both_flags = sum(1 for m in markers.values() if m["forced"] and m["superseded"])
    plain = sum(1 for m in markers.values() if not m["forced"] and not m["superseded"])
    forced_pass = sorted(k for k in forced if markers[k]["forced_failure"].strip() in ("", "none"))
    fig("completion_markers_by_close_kind",
        f"{len(markers)} = {plain} unflagged + {len(forced)} forced + {len(supers)} superseded; "
        f"forced split: {len(forced) - len(forced_pass)} gate failed, {len(forced_pass)} "
        f"forced_failure none ({', '.join(forced_pass) or '-'}); "
        f"both flags: {both_flags}; forced/superseded key with a value other than 'yes': "
        f"{sum(m['flag_other'] for m in markers.values())}; superseded: {', '.join(supers) or '-'}",
        "forced = marker holds 'forced: yes' (task.sh done --force); 'gate failed' = forced_failure: "
        "names a leg; 'forced_failure none' = the gate ran and passed and --force was used for another "
        "reason (e.g. closing a duplicate); superseded = 'superseded: yes' "
        "(closed as superseded by another task, superseded_by:; written outside done); unflagged = "
        "neither flag, the marker task.sh done writes after its gate passes (git cannot show that "
        "every such file was written by done)", "kv parse of .aurora/done/* at --rev")
    fig("completion_markers_without_finished", sum(1 for m in markers.values() if not m["finished"]),
        "markers without a parseable finished: line", "kv parse")
    fig("completion_marker_paths_deleted", len(deletions(repo, rev, ".aurora/done/")),
        "marker paths ever deleted before --rev (renames count as delete + add)",
        "git log --no-renames --diff-filter=D -- .aurora/done/")
    for tz in TZS:
        fig(f"completion_markers_in_window_{short(tz)}", mtotal(tz, "markers_by_finished"),
            f"markers whose finished: falls on {lo}..{hi} in {tz}", "completions-by-day.tsv")
        fig(f"completion_markers_per_day_finished_{short(tz)}", joined(mseries(tz, "markers_by_finished")),
            f"markers per {tz} day by finished:", "completions-by-day.tsv")
        fig(f"completion_markers_forced_per_day_finished_{short(tz)}",
            f"{joined(mseries(tz, 'markers_forced_by_finished'))}; window total "
            f"{mtotal(tz, 'markers_forced_by_finished')}",
            f"markers holding 'forced: yes' per {tz} day by finished:",
            "completions-by-day.tsv column markers_forced_by_finished")
        fig(f"completion_markers_superseded_per_day_finished_{short(tz)}",
            f"{joined(mseries(tz, 'markers_superseded_by_finished'))}; window total "
            f"{mtotal(tz, 'markers_superseded_by_finished')}",
            f"markers holding 'superseded: yes' per {tz} day by finished:",
            "completions-by-day.tsv column markers_superseded_by_finished")
        fig(f"completion_markers_per_day_first_commit_{short(tz)}",
            joined(mseries(tz, "markers_by_first_commit")),
            f"markers per {tz} day by author date of the commit that first added the file",
            "git log --reverse --no-renames --diff-filter=A -- .aurora/done/")
        fig(f"completion_markers_per_day_first_commit_committer_{short(tz)}",
            joined(mseries(tz, "markers_by_first_commit_committer_date")),
            f"markers per {tz} day by committer date of the commit that first added the file",
            "completions-by-day.tsv column markers_by_first_commit_committer_date")
    lag = sorted((madd[p][1] - markers[base(p)]["finished"]).total_seconds() / 3600
                 for p in mpaths if markers[base(p)]["finished"])
    fig("marker_commit_lag_hours", f"median {statistics.median(lag):.2f}; max {lag[-1]:.1f}; "
        f"over 24 h: {sum(1 for x in lag if x > 24)}; negative: {sum(1 for x in lag if x < 0)}",
        "first-add commit author date minus the marker's finished:, in hours", "per marker")
    owners = [m["owner"] for m in markers.values()]
    named = [o for o in owners if not PLACEHOLDER.match(o)]
    held = collections.Counter(o for o in owners if PLACEHOLDER.match(o))
    issued = [m for m in markers.values() if ISSUED.match(m["owner"])]

    def ident_counts(os_):
        return (f"{len(set(os_))} (issued {len({o for o in os_ if ISSUED.match(o)})}, "
                f"bare {len({o for o in os_ if not ISSUED.match(o)})})")

    fig("agent_identities_distinct_full", ident_counts(owners),
        "distinct owner: strings over all completion markers at --rev, placeholder owners included; "
        "an issued id is minted per session, so issued distinct ~ sessions that completed at least "
        "one task", "len(set(owner))")
    fig("agent_identities_distinct_stems", len({o.split(".", 1)[0] for o in owners}),
        "distinct owner: names, cut at the first \".\" (drops the per-session suffix of issued ids), "
        "placeholder owners included", "len(set(owner.split('.')[0]))")
    fig("owner_placeholders",
        f"{sum(held.values())} markers, {len(held)} distinct strings ("
        + ", ".join(f"{o or '<empty>'} {n}" for o, n in sorted(held.items())) + ")",
        "markers whose owner: names no agent: empty, 'unknown' (task.sh done's fallback when the "
        "task was not claimed) or the harness name 'opencode' / 'opencode-<suffix>'", PLACEHOLDER.pattern)
    fig("agent_identities_distinct_full_excluding_placeholders", ident_counts(named),
        "agent_identities_distinct_full without the placeholder owners", "len(set(owner)) - placeholders")
    fig("agent_identities_distinct_stems_excluding_placeholders", len({o.split(".", 1)[0] for o in named}),
        "agent_identities_distinct_stems without the placeholder owners", "stems - placeholders")
    malformed = sorted({o for o in named if not ISSUED.match(o) and "." in o})
    fig("markers_with_issued_identity",
        f"{len(issued)}; first finished {iso(min(m['finished'] for m in issued))}" if issued else 0,
        "markers whose owner matches <name>.<YYYYMMDD>-<HHMMSS>-<3 hex>", ISSUED.pattern)
    fig("markers_with_bare_identity", len(markers) - len(issued),
        "markers whose owner is anything else (bare, self-declared names, malformed issued-like "
        "strings and placeholders)", "not issued")
    fig("markers_with_bare_identity_by_kind",
        f"named {sum(1 for o in named if not ISSUED.match(o))}; placeholder {sum(held.values())}; "
        f"malformed issued-like strings among the named: {len(malformed)} ({', '.join(malformed) or '-'})",
        "markers_with_bare_identity split into a bare agent name and a placeholder owner",
        "PLACEHOLDER; '.' in a non-issued owner")

    d41 = markers_at(repo, args.d41)
    d41_time = utc(git(repo, "log", "-1", "--format=%aI", args.d41).strip())
    four = window[:4]
    d41_series = {tz: [sum(1 for m in d41.values() if m["finished"] and day(m["finished"], tz) == d)
                       for d in four] for tz in TZS}
    d41_last = max((m["finished"] for m in d41.values() if m["finished"]), default=None)
    fig("d41_markers_per_day_at_d41_commit",
        "; ".join(f"{tz} {joined(d41_series[tz])}" for tz in TZS) + f"; commit time {both(d41_time)}"
        + (f"; latest finished in the snapshot {both(d41_last)}" if d41_last else ""),
        f"markers present at the D41 commit ({args.d41}) per day {four[0]}..{four[-1]} by finished:; "
        "the fourth day holds only the markers present at the commit, the latest of which finished "
        "at the time given", "git ls-tree <d41> -- .aurora/done/")
    for label, at in (("parent", f"{args.d41}^"), ("commit", args.d41)):
        b = blobs(repo, [f"{at}:.aurora/tasks.tsv", f"{at}:.aurora/ideas.tsv",
                         f"{at}:.aurora/ideas-archive.tsv"])
        trows = [l.split("\t") for l in (b[f"{at}:.aurora/tasks.tsv"] or "").splitlines()
                 if l.strip() and not l.startswith("#")]
        titles = [len(r[4]) for r in trows if len(r) >= 5]
        parts = []
        if titles:
            parts.append(f"tasks.tsv {len(trows)} rows, mean title {sum(titles) / len(titles):.0f} chars, "
                         f"{sum(1 for t in titles if t > 1000)} over 1000")
        for f in (".aurora/ideas.tsv", ".aurora/ideas-archive.tsv"):
            text = b[f"{at}:{f}"]
            if text is None:
                continue
            irows = [l.split("\t") for l in text.splitlines() if IDEA_ID.match(l.split("\t", 1)[0])]
            parts.append(f"{base(f)} {len(irows)} rows, {len(text.encode())} bytes, "
                         f"{sum(1 for r in irows if len(r) > 1 and r[1].strip() == 'open')} open")
        fig(f"d41_board_state_at_d41_{label}", "; ".join(parts) or "-",
            f"board files at {at}: title = 5th tab field of a tasks.tsv row; open = status field 'open' "
            "(D41 cites titles averaging 699 chars, 25 over 1000, and 62 open of 140 ideas)",
            "git cat-file --batch")

    fig("tasks_on_board_at_rev", len([p for p in ls(repo, rev, ".aurora/tasks.d/") if p.endswith(".tsv")]),
        ".aurora/tasks.d/*.tsv at --rev (README.md excluded)", "git ls-tree")
    fig("tasks_ever_filed", len(tasks),
        "distinct task ids ever on the board (.aurora/tasks.tsv rows or .aurora/tasks.d files) up to --rev",
        "first_on_board()")
    tdel = deletions(repo, rev, ".aurora/tasks.d/")
    fig("tasks_tasksd_files", f"{len(tfrag)} ever added; deleted {len(tdel)} "
        f"({', '.join(base(p) for p in tdel) or '-'}); only ever in tasks.tsv: "
        f"{', '.join(sorted(set(tasks) - {base(p)[:-4] for p in tfrag})) or '-'}",
        "tasks.d file history", "git log --no-renames --diff-filter=A / D -- .aurora/tasks.d/")
    mig = collections.Counter(v[0] for v in tfrag.values()).most_common(1)
    if mig:
        fig("tasksd_migration_commit", f"{mig[0][0][:8]} adds {mig[0][1]} tasks.d files",
            "the commit adding the most tasks.d files (migration S2)", "adds()")
    for tz in TZS:
        fig(f"tasks_filed_in_window_{short(tz)}", mtotal(tz, "tasks_filed_board"),
            f"task ids first on the board on {lo}..{hi} ({tz})", "first_on_board()")
        fig(f"tasks_filed_per_day_{short(tz)}", joined(mseries(tz, "tasks_filed_board")),
            f"task ids first on the board per {tz} day (author date)", "completions-by-day.tsv")
        fig(f"tasks_filed_per_day_committer_{short(tz)}", joined(mseries(tz, "tasks_filed_board_committer_date")),
            f"task ids first on the board per {tz} day, dated by committer date",
            "completions-by-day.tsv column tasks_filed_board_committer_date")
    no_task = sorted(k for k in markers if k not in tasks)
    fig("markers_without_board_task", f"{len(no_task)} ({', '.join(no_task) or '-'})",
        "completion markers whose id never appears on the board", "set(markers) - set(tasks)")

    fig("ideas_in_ideasd_at_rev", len([p for p in ls(repo, rev, ".aurora/ideas.d/") if p.endswith(".tsv")]),
        ".aurora/ideas.d/*.tsv at --rev (README.md excluded); open and closed ideas filed since "
        "the archive freeze", "git ls-tree")
    nums = sorted(int(i.split("-")[1]) for i in ideas)
    gaps = sorted(set(range(1, nums[-1] + 1)) - set(nums)) if nums else []
    fig("ideas_ever_filed", f"{len(ideas)}; ids IDEA-{nums[0]}..IDEA-{nums[-1]}; numbers below the "
        f"highest with no idea row: {len(gaps)} (see idea_number_gaps)" if nums else 0,
        "distinct IDEA-<n> ids ever a row of ideas.tsv, ideas-archive.tsv or ideas.d/ up to --rev "
        "(comment lines are not rows)", "first_on_board()")
    w_now, w_ever = set(), set()
    wb = blobs(repo, [f"{rev}:{p}" for p in WAIVER_FILES])
    for p in WAIVER_FILES:
        w_now |= gap_waivers_in(wb[f"{rev}:{p}"])
        for _, _, _, text in versions(repo, rev, p):
            w_ever |= gap_waivers_in(text)
    g_now = [n for n in gaps if f"IDEA-{n}" in w_now]
    g_old = [n for n in gaps if f"IDEA-{n}" in w_ever and f"IDEA-{n}" not in w_now]
    g_none = [n for n in gaps if f"IDEA-{n}" not in w_ever]
    fig("idea_number_gaps",
        f"{len(gaps)}: idea-gap waiver line at --rev {len(g_now)} ({joined(g_now) or '-'}); "
        f"waiver line only in earlier commits {len(g_old)} ({joined(g_old) or '-'}); "
        f"no waiver line in any commit up to --rev {len(g_none)} ({joined(g_none) or '-'}); "
        f"waived numbers that do have a row: {len({w for w in w_ever if w in ideas})}",
        "IDEA numbers below the highest filed one with no row in any committed idea file, classified "
        "by '# lint-waive: idea-gap IDEA-<n>' comment lines (the board's record of a number left "
        "unused) in " + ", ".join(WAIVER_FILES) + "; a waiver dropped later counts as 'earlier "
        "commits only'; burn and mint records are refs on the board remote (refs/aurora/ids/*), "
        "not committed files, and are not read here",
        "git log -- <waiver files>; regex " + GAP_WAIVER.pattern)
    for tz in TZS:
        fig(f"ideas_filed_in_window_{short(tz)}", mtotal(tz, "ideas_filed_board"),
            f"idea ids first filed on {lo}..{hi} ({tz})", "first_on_board()")
        fig(f"ideas_filed_per_day_{short(tz)}", joined(mseries(tz, "ideas_filed_board")),
            f"idea ids first filed per {tz} day (author date)", "completions-by-day.tsv")
        fig(f"ideas_filed_per_day_committer_{short(tz)}", joined(mseries(tz, "ideas_filed_board_committer_date")),
            f"idea ids first filed per {tz} day, dated by committer date",
            "completions-by-day.tsv column ideas_filed_board_committer_date")
    for tz in TZS:
        diffs = []
        for k, *_ in dated:
            a_, c_ = mseries(tz, k), mseries(tz, f"{k}_committer_date")
            moved = [f"{d[5:]} {x}->{y}" for d, x, y in zip(window, a_, c_) if x != y]
            diffs.append(f"{k}: {', '.join(moved) or 'same'} (window total {mtotal(tz, k)}"
                         f"/{mtotal(tz, k + '_committer_date')})")
        fig(f"commit_dated_series_author_vs_committer_{short(tz)}", "; ".join(diffs),
            f"for every commit-dated series in completions-by-day.tsv, the {tz} days whose count "
            "changes from author date to committer date (author->committer), and the window totals "
            "(author/committer)", "columns <series> vs <series>_committer_date")

    # ---------------------------------------------------------------- stats
    fig("stats_rows_at_rev", len(srows), ".aurora/stats.d/*.tsv at --rev, one file per session",
        "git ls-tree -- .aurora/stats.d/")
    if telemetry:
        fig("telemetry_commit", f"{telemetry[0][:8]} {both(telemetry[1])} \"{telemetry[2][:80]}\"",
            "earliest commit adding any .aurora/stats.d row", "adds()")
    fig("stats_rows_at_rev_backfilled", sum(1 for s in srows.values() if s["backfill"]),
        "stats.d rows at --rev whose file first entered git in the telemetry commit",
        "git log --no-renames --diff-filter=A -- .aurora/stats.d/")
    for hours in LATE_HOURS:
        late = collections.Counter(s["added_sha"][:8] for s in srows.values()
                                   if s["lag_h"] is not None and s["lag_h"] > hours)
        fig(f"stats_rows_at_rev_committed_over_{hours}h_after_end",
            f"{sum(late.values())} ({'; '.join(f'{k}: {v}' for k, v in sorted(late.items()))})",
            f"rows whose file first entered git more than {hours} h after the session's ended "
            "(written after the fact), by adding commit (author date)", "added - ended")
    fig("commit_dated_lags_by_committer_date",
        "; ".join(f"stats rows over {h} h: {sum(1 for s in srows.values() if s['lag_h_c'] is not None and s['lag_h_c'] > h)}"
                  for h in LATE_HOURS)
        + f"; markers over 24 h: "
          f"{sum(1 for p in mpaths if markers[base(p)]['finished'] and (madd[p][3] - markers[base(p)]['finished']).total_seconds() > 24 * 3600)}",
        "the late-row and marker-lag counts above, recomputed with the committer date of the adding "
        "commit", "added (committer) - ended / finished")
    other_bf = collections.Counter(s["added_sha"][:8] for s in srows.values()
                                   if not s["backfill"] and "backfill" in s["subject"].lower())
    fig("stats_rows_added_by_other_commits_mentioning_backfill",
        f"{sum(other_bf.values())} ({'; '.join(f'{k}: {v}' for k, v in sorted(other_bf.items())) or '-'})",
        "rows first added by a later commit whose subject contains 'backfill' (sensitivity only: a "
        "subject match is not the backfill rule; e.g. 3842c32a's subject is about task attribution "
        "for the telemetry commit's backfilled rows, and the rows it adds are not in that set)",
        "subject match")
    for tz in TZS:
        fig(f"stats_rows_at_rev_started_in_window_{short(tz)}", mtotal(tz, "sessions_statsd_at_rev"),
            f"stats.d rows at --rev whose started falls on {lo}..{hi} ({tz})", "completions-by-day.tsv")
    fig("stats_all_rows", f"{len(allrows)} data rows; {len(header)} columns; malformed rows {bad}; "
        f"ends with newline: {'yes' if final_nl else 'no'}",
        f"non-empty lines of {args.stats} after the header, split on TAB (without a final newline "
        "`wc -l` reports header + rows - 1)", "split")
    fig("stats_all_started_range", f"{iso(min(r['_started'] for r in allrows))} .. "
        f"{iso(max(r['_started'] for r in allrows))}", "min and max started in stats-all.tsv", "")
    for tz in TZS:
        w_ = [r for r in allrows if in_win(day(r["_started"], tz))]
        fig(f"stats_all_rows_in_window_{short(tz)}", len(w_),
            f"stats-all.tsv rows whose started falls on {lo}..{hi} in {tz}", "day(started)")
        fig(f"stats_all_rows_in_window_{short(tz)}_backfilled", sum(1 for r in w_ if r["_backfill"]),
            "of those, rows whose stats.d file first entered git in the telemetry commit", "join on session")
        missing = [r for r in w_ if not r["_at_rev"]]
        notes = []
        for r in missing:
            a = adds(repo, "--all", f".aurora/stats.d/{r['session']}.tsv")
            when = min((v for v in a.values()), key=lambda v: v[1], default=None)
            notes.append(f"{r['session']} kind={r['session_kind']} started {r['started']} ended {r['ended']}"
                         f" first committed {when[0][:8] + ' ' + iso(when[1]) if when else 'never'}")
        fig(f"stats_all_rows_in_window_{short(tz)}_absent_at_rev", f"{len(missing)} ({'; '.join(notes) or '-'})",
            "window rows with no stats.d file at --rev", "join on session; git log --all for the add")
        fig(f"sessions_per_day_{short(tz)}", joined(mseries(tz, "sessions_stats_all")),
            f"stats-all.tsv rows per {tz} day of started", "completions-by-day.tsv")
    wr = [r for r in allrows if in_win(day(r["_started"], "UTC"))]
    if telemetry:
        pre = [r for r in wr if r["_started"] < telemetry[1]]
        fig("stats_all_rows_in_window_started_before_telemetry",
            f"{len(pre)}; of which backfilled {sum(1 for r in pre if r['_backfill'])}; "
            f"backfilled rows started after it {sum(1 for r in wr if r['_backfill'] and r['_started'] >= telemetry[1])}",
            "window rows (UTC) whose session started before the telemetry commit's author date",
            "started < telemetry commit")
    src = collections.Counter((r["task_source"], r["_backfill"]) for r in wr)
    fig("stats_all_window_task_source_by_backfill",
        "; ".join(f"{k[0]}/{'backfilled' if k[1] else 'not-backfilled'}={v}" for k, v in sorted(src.items())),
        "window rows (UTC) by task_source and backfill flag (claim-log and marker-window are the "
        "TOOL-77 task-attribution joins for backfilled rows)", "Counter")
    s0 = min(r["_started"] for r in wr)
    e0 = max(utc(r["ended"]) for r in wr if r["ended"] != "-")
    fig("session_span_in_window", f"{iso(s0)} .. {iso(e0)} = {(e0 - s0).total_seconds() / 3600:.1f} h "
        f"= {(e0 - s0).total_seconds() / 86400:.2f} days",
        "first started to last ended over window rows (UTC)", "")

    # ------------------------------------------------------ 14 vs 15 days
    el = head["adate"] - first["adate"]
    fig("calendar_dates_in_window", len(window), f"calendar dates {lo}..{hi} inclusive", "")
    fig("elapsed_first_commit_to_rev",
        f"{el.days} d {el.seconds // 3600} h {el.seconds % 3600 // 60} min = {el.total_seconds() / 86400:.2f} days",
        "author date of --rev minus author date of the first commit", "")
    fig("window_days_with_commits", "; ".join(
        f"{tz} {sum(1 for x in cseries(tz, 'commits') if x)} (zero: "
        f"{', '.join(d for d, x in zip(window, cseries(tz, 'commits')) if not x) or '-'})" for tz in TZS),
        "window days with at least one commit (author date)", "commits-by-day.tsv")

    # ------------------------------------------------------------- checks
    series = {f"{b}/{tz}": cseries(tz, "commits" if b == "author" else "commits_by_committer_date")
              for b in ("author", "committer") for tz in TZS}

    def match(target, cands):
        hit = [k for k, v in cands.items() if v == target]
        if hit:
            return "reproduces exactly as " + " and ".join(hit)
        k0 = next(iter(cands))
        diff = [f"{d[5:]} {t}->{v}" for d, t, v in zip(window, target, cands[k0]) if t != v]
        return f"no exact match; vs {k0}: " + ", ".join(diff)

    fig("check:second_count_commits_per_day", match(SECOND_COUNT["commits_per_day_utc"], series),
        "second count " + joined(SECOND_COUNT["commits_per_day_utc"]), "compare with commits_per_day_*")
    mser = {f"finished/{tz}": mseries(tz, "markers_by_finished") for tz in TZS}
    mser.update({f"first-commit/{tz}": mseries(tz, "markers_by_first_commit") for tz in TZS})
    fig("check:second_count_markers_per_day",
        match(SECOND_COUNT["markers_per_day_utc"], mser) + f"; total {sum(SECOND_COUNT['markers_per_day_utc'])}",
        "second count " + joined(SECOND_COUNT["markers_per_day_utc"]), "compare with completion_markers_per_day_*")
    running = {c["sha"]: i + 1 for i, c in enumerate(cs)} if merges == 0 else {}
    at = next((c for c in cs if running.get(c["sha"]) == DRAFT["commits"]), None)
    later_than_first = sum(1 for c in cs if lo < day(c["adate"], "UTC") <= hi)
    wtotal = ctotal("UTC", "commits")
    msg = (f"window total {wtotal} ({wtotal - DRAFT['commits']:+d}); reading A, window minus its first "
           f"day ({late_lo}..{hi}): {later_than_first}")
    if at:
        msg += f"; reading B, running count at commit {at['sha'][:8]} {both(at['adate'])}: {DRAFT['commits']}"
    elif merges:
        msg += "; reading B: not computed (the history has merges, so a running count has no single order)"
    else:
        msg += f"; reading B: not reached (only {len(cs)} commits reachable from --rev)"
    fig("check:draft_commits_687", msg,
        "two definitions that each give the draft's 687; nothing in the draft says which was used",
        "commits-by-day.tsv; running count along the linear history")
    lo_, hi_ = DRAFT["commits_per_day_range"]
    fig("check:draft_13_42_per_day", "; ".join(
        f"{k}: {sum(1 for x in v if lo_ <= x <= hi_)}/{len(window)} days in range" for k, v in
        list(series.items()) + [("markers finished/UTC", mseries("UTC", "markers_by_finished")),
                                ("task commits/UTC", cseries("UTC", "task_commits"))]),
        f"how many window days fall inside the draft's {lo_}-{hi_} commits/day; none of these series "
        "has that range", "count of days in range")
    fig("check:draft_d41_19_13_25_5",
        f"draft {joined(DRAFT['d41_completions'])}; markers at {args.d41} by Stockholm finished: "
        f"{joined(d41_series['Europe/Stockholm'])}; same days at --rev (Stockholm): "
        f"{joined(mseries('Europe/Stockholm', 'markers_by_finished')[:4])}, (UTC): "
        f"{joined(mseries('UTC', 'markers_by_finished')[:4])}",
        "D41's four-day series is a snapshot taken at the D41 commit, with the fourth day partial",
        "d41_markers_per_day_at_d41_commit")
    fig("check:sessions_583", f"stats-all.tsv window rows UTC "
        f"{sum(1 for r in allrows if in_win(day(r['_started'], 'UTC')))}, Stockholm "
        f"{sum(1 for r in allrows if in_win(day(r['_started'], 'Europe/Stockholm')))}; stats.d at --rev {len(srows)}",
        f"draft {DRAFT['sessions']}", "stats_all_rows_in_window_*")
    fig("check:backfilled_166", f"telemetry-commit rule {sum(1 for r in wr if r['_backfill'])}; second count "
        f"{SECOND_COUNT['backfilled']}", "rows backfilled by migration T", "stats_all_rows_in_window_utc_backfilled")
    fig("check:14_vs_15_days", f"{len(window)} calendar dates; {el.total_seconds() / 86400:.2f} days first "
        f"commit to --rev; {(e0 - s0).total_seconds() / 86400:.2f} days first session start to last "
        f"session end; {sum(1 for x in cseries('UTC', 'commits') if x)} dates with a commit",
        "'fourteen days' is the elapsed time; the window spans fifteen calendar dates",
        "calendar_dates_in_window, elapsed_first_commit_to_rev, session_span_in_window")

    tsv_out(out / "activity-summary.tsv", summary, ["figure", "value", "definition", "rule"])
    for s in summary:
        print(f"{s['figure']}\t{s['value']}")
    print(scrub(f"wrote {out / 'commits-by-day.tsv'}, {out / 'completions-by-day.tsv'}, "
                f"{out / 'activity-summary.tsv'}"))


if __name__ == "__main__":
    main()
