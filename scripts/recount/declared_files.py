#!/usr/bin/env python3
"""Declared files: what a task declared, what its commits changed, what the gate selects.

A task row on the board declares the files that the task owns (the `files` cell
of .aurora/tasks.d/<id>.tsv). Two things in the coordination layer read that
declaration and never the change itself: the check for overlap between tasks, and
the selection of the gate's three conditional checks. This script measures both
sides from the git objects of the study repository (a submodule of this one) and
writes three tables:

    analysis/recount/declared-by-task.tsv     one row per completed task: which
                                              conditional checks its declaration selects
    analysis/recount/declared-by-commit.tsv   one row per task commit: files changed
                                              outside the task's declaration, by area
    analysis/recount/declared-summary.tsv     one row per headline figure, with its definition

Everything is read from git objects (never from a working tree), so the tables can
be rebuilt at any --rev. Output is sorted and carries no timestamp of "now".
Python 3.9 standard library only. No personal data is read: the tables carry task
ids, commit hashes, dates and paths.

Definitions
-----------
Declaration
    The `files` cell of a task's row, split at commas; "-" or an empty cell
    declares nothing. The row changed shape during the trial: at --rev it has four
    tab-separated columns (id, dependencies, files, description), and for some
    days it had five, with a rank between the id and the dependencies. The files
    are therefore read as the second-to-last column of a row of four or five
    columns; a row of any other shape stops the script. An entry covers a path
    when it equals the path or is a directory prefix of it ("crate/src/geometry"
    covers "crate/src/geometry/seed.rs"). No entry at --rev contains a wildcard.

Completed task (declared-by-task.tsv)
    A marker .aurora/done/<id> in the tree at --rev (.gitkeep excluded) whose task
    has a row at --rev. `finished` and `forced` are read from the marker.

Conditional checks (declared-by-task.tsv)
    The gate at --rev runs five checks for every task and three only when the
    declaration selects them (scripts/task.sh, owned_shell_scripts and
    row_owns_web_input):
        shell   shellcheck and the self-test: a declared path ends in ".sh", or a
                declared directory holds a "*.sh" file
        web     the interface build and type check: a declared path matches
                *.svelte, *.ts, tsconfig* or */tsconfig*, or a declared directory
                holds a "*.svelte", "*.ts" or "tsconfig*" file
    "Holds" is evaluated here on the tree at --rev; the gate evaluated it on the
    working tree at the time of the run. The table therefore says which checks a
    declaration SELECTS, not which checks ran: a forced completion skips the
    result, two of the checks can pass from a cache, and the selection itself
    entered the script in the commit that first contains row_owns_web_input
    (summary row selection_introduced). Completions are split at that commit by
    their `finished:` time.

Task commit (declared-by-commit.tsv)
    A commit reachable from --rev whose subject starts with "<id>: ", where <id>
    has a row at --rev (the definition of scripts/recount/activity.py). Before the
    first such commit the operator committed many agents' work at once in [WIP]
    snapshots, which cannot be attributed to a task.

Declaration used for a commit
    The task's row in the commit's own tree when it exists there (column
    declared_as_of = "commit"); otherwise the row at --rev ("rev"). The one-row
    fragments exist from the commit that created .aurora/tasks.d; earlier commits
    are compared with the declaration as it stood at --rev.

Files changed
    `git diff-tree -r -M --root --no-commit-id --name-status -z <commit>`: every
    path added, modified or deleted; a rename counts as its new path.

Area of a path (as in scripts/recount/activity.py)
    rust      top-level directory whose name starts with "crate", plus the root Cargo.toml
    web       src/
    scripts   scripts/
    aurora    .aurora/
    plan      PLAN.md, PLAN.d/, SESSIONS.md, SESSIONS.d/
    other     everything else
    "Application source" is rust + web. The areas aurora and plan hold the layer's
    own records (rows, markers, session logs, plan fragments), which every task
    writes; they are counted but are not part of any headline.

Checks not selected (declared-by-commit.tsv)
    changed_shell / changed_web: the commit changed at least one path that the
    gate's selection would recognize (a "*.sh" file; a "*.svelte", "*.ts" or
    "tsconfig*" file). selects_shell / selects_web: the declaration used for the
    commit selects the check, with directories expanded on the tree at --rev. A
    commit with changed_web = 1 and selects_web = 0 changed interface files under
    a declaration that did not select the interface check; likewise for shell.
    Whether the check ran for another reason cannot be read from git.

What the commit table does not show
    A file outside the declaration is not a collision: no other task need have
    declared or changed it. A path can also leave the declaration by a rename or
    by the split of a file into a directory. The table measures how far the
    declaration can be trusted as a description of the change, which is what the
    overlap check and the gate's selection rest on.
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DEFAULT_REPO = ROOT / "code" / "northern-lights"
DEFAULT_OUT = ROOT / "analysis" / "recount"
DEFAULT_REV = "e0324546"

PHASES = (
    ("loose running", "2026-08-05", "2026-08-09"),
    ("hardening", "2026-08-10", "2026-08-11"),
    ("steady running", "2026-08-12", "2026-08-19"),
)
AREAS = ("rust", "web", "scripts", "aurora", "plan", "other")
WEB_NAME = re.compile(r"(\.svelte|\.ts)$|(^|/)tsconfig[^/]*$")


class Git:
    def __init__(self, repo: Path) -> None:
        self.repo = repo
        self._batch = subprocess.Popen(
            ["git", "-C", str(repo), "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )

    def run(self, *args: str) -> str:
        out = subprocess.run(
            ["git", "-C", str(self.repo), *args], capture_output=True, check=True
        )
        return out.stdout.decode("utf-8")

    def blob(self, spec: str) -> str | None:
        """Content of <rev>:<path>, or None when the object does not exist."""
        assert self._batch.stdin and self._batch.stdout
        self._batch.stdin.write(spec.encode("utf-8") + b"\n")
        self._batch.stdin.flush()
        header = self._batch.stdout.readline().decode("utf-8").rstrip("\n")
        if header.endswith(" missing"):
            return None
        size = int(header.rsplit(" ", 1)[1])
        data = self._batch.stdout.read(size)
        self._batch.stdout.read(1)  # the newline that follows every object
        return data.decode("utf-8", errors="replace")

    def close(self) -> None:
        assert self._batch.stdin
        self._batch.stdin.close()
        self._batch.wait()


def utc(stamp: str) -> datetime:
    """Parse an ISO-8601 timestamp that carries an offset or "Z"."""
    parsed = datetime.fromisoformat(stamp.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        sys.exit(f"timestamp without a UTC offset: {stamp!r}")
    return parsed.astimezone(timezone.utc)


def stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def phase_of(day: str) -> str:
    for name, first, last in PHASES:
        if first <= day <= last:
            return name
    return "outside the window"


def area_of(path: str) -> str:
    top = path.split("/", 1)[0]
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


def declared(row: str, where: str) -> list[str]:
    cells = row.split("\n", 1)[0].split("\t")
    if len(cells) not in (4, 5):
        sys.exit(f"{where}: a task row of {len(cells)} columns; expected 4 or 5")
    return [e.strip().rstrip("/") for e in cells[-2].split(",") if e.strip() not in ("", "-")]


def covers(entries: list[str], path: str) -> bool:
    return any(path == e or path.startswith(e + "/") for e in entries)


def under(entries: list[str], tree: list[str]) -> list[str]:
    """The declared paths, with every declared directory expanded to its files."""
    out: list[str] = []
    for entry in entries:
        inside = [p for p in tree if p.startswith(entry + "/")]
        out.extend(inside if inside else [entry])
    return out


def write(path: Path, header: list[str], rows: list[list[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}%" if whole else "n/a"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--rev", default=DEFAULT_REV)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    git = Git(args.repo)
    rev = git.run("rev-parse", "--short=8", args.rev).strip()
    tree = [p for p in git.run("ls-tree", "-r", "--name-only", "-z", rev).split("\0") if p]

    rows_at_rev: dict[str, list[str]] = {}
    for path in tree:
        if path.startswith(".aurora/tasks.d/") and path.endswith(".tsv"):
            task = path[len(".aurora/tasks.d/") : -len(".tsv")]
            rows_at_rev[task] = declared(git.blob(f"{rev}:{path}") or "", f"{rev}:{path}")

    # When the selection of the conditional checks entered the script.
    first = git.run(
        "log", "--reverse", "--format=%H%x09%cI", "-Srow_owns_web_input", rev, "--", "scripts/task.sh"
    ).splitlines()[0]
    selection_commit, selection_when = first.split("\t")
    selection_from = utc(selection_when)

    # ---- completed tasks and the checks their declarations select -------------
    by_task: list[list[object]] = []
    for path in tree:
        if not path.startswith(".aurora/done/") or path.endswith(".gitkeep"):
            continue
        task = path[len(".aurora/done/") :]
        if task not in rows_at_rev:
            continue
        marker = dict(
            line.split(":", 1) for line in (git.blob(f"{rev}:{path}") or "").splitlines() if ":" in line
        )
        finished = utc(marker["finished"])
        entries = rows_at_rev[task]
        files = under(entries, tree)
        shell = any(p.endswith(".sh") for p in files)
        web = any(WEB_NAME.search(p) for p in files)
        by_task.append(
            [
                task,
                stamp(finished),
                "after" if finished >= selection_from else "before",
                "yes" if marker.get("forced", "").strip() == "yes" else "no",
                len(entries),
                int(shell),
                int(web),
            ]
        )
    by_task.sort(key=lambda r: (r[1], r[0]))
    write(
        args.out / "declared-by-task.tsv",
        ["task", "finished", "selection_in_force", "forced", "declared_entries", "selects_shell", "selects_web"],
        by_task,
    )

    # ---- task commits and the files they changed outside the declaration ------
    by_commit: list[list[object]] = []
    log = git.run("log", "--reverse", "--format=%H%x09%aI%x09%s", rev).splitlines()
    for line in log:
        commit, authored, subject = line.split("\t", 2)
        head = subject.split(": ", 1)
        if len(head) < 2 or head[0] not in rows_at_rev:
            continue
        task = head[0]
        own = git.blob(f"{commit}:.aurora/tasks.d/{task}.tsv")
        entries = declared(own, f"{commit[:8]}:{task}") if own is not None else rows_at_rev[task]
        status = git.run(
            "diff-tree", "-r", "-M", "--root", "--no-commit-id", "--name-status", "-z", commit
        ).split("\0")
        changed: list[str] = []
        i = 0
        while i < len(status) and status[i]:
            if status[i][0] in "RC":
                changed.append(status[i + 2])
                i += 3
            else:
                changed.append(status[i + 1])
                i += 2
        outside = Counter(area_of(p) for p in changed if not covers(entries, p))
        files = under(entries, tree)
        flags = [
            int(any(p.endswith(".sh") for p in changed)),
            int(any(p.endswith(".sh") for p in files)),
            int(any(WEB_NAME.search(p) for p in changed)),
            int(any(WEB_NAME.search(p) for p in files)),
        ]
        example = sorted(p for p in changed if not covers(entries, p) and area_of(p) in ("rust", "web"))
        day = stamp(utc(authored))[:10]
        by_commit.append(
            [commit[:8], stamp(utc(authored)), phase_of(day), task, "commit" if own is not None else "rev", len(entries), len(changed)]
            + [outside[a] for a in AREAS]
            + flags
            + ["; ".join(example[:3])]
        )
    write(
        args.out / "declared-by-commit.tsv",
        ["commit", "authored_utc", "phase", "task", "declared_as_of", "declared_entries", "files_changed"]
        + [f"outside_{a}" for a in AREAS]
        + ["changed_shell", "selects_shell", "changed_web", "selects_web"]
        + ["outside_application_examples"],
        by_commit,
    )
    git.close()

    # ---- summary ----------------------------------------------------------------
    summary: list[list[object]] = []

    def add(key: str, value: str, definition: str) -> None:
        summary.append([key, value, definition])

    add("rev", rev, "the commit at which the study repository is read")
    add(
        "selection_introduced",
        f"{selection_commit[:8]} {stamp(selection_from)}",
        "first commit of scripts/task.sh that contains row_owns_web_input (committer date): from here the gate selects its conditional checks from the declaration",
    )

    def selection_rows(label: str, rows: list[list[object]]) -> None:
        n = len(rows)
        shell = sum(1 for r in rows if r[5])
        web = sum(1 for r in rows if r[6])
        both = sum(1 for r in rows if r[5] and r[6])
        neither = sum(1 for r in rows if not r[5] and not r[6])
        add(f"completed_tasks_{label}", str(n), "completion markers at --rev whose task has a row")
        add(f"selects_shell_{label}", f"{shell} ({pct(shell, n)})", "declaration selects shellcheck and the self-test")
        add(f"selects_web_{label}", f"{web} ({pct(web, n)})", "declaration selects the interface build and type check")
        add(f"selects_both_{label}", f"{both} ({pct(both, n)})", "declaration selects all three conditional checks")
        add(f"selects_neither_{label}", f"{neither} ({pct(neither, n)})", "declaration selects none: the five unconditional checks only")

    selection_rows("all", by_task)
    selection_rows("after_selection", [r for r in by_task if r[2] == "after"])
    nothing = sum(1 for r in by_task if r[4] == 0)
    add("completed_tasks_declaring_nothing", str(nothing), 'completed tasks whose declaration is empty or "-"')

    n = len(by_commit)
    col = {a: 7 + i for i, a in enumerate(AREAS)}
    add("task_commits", f"{n}; distinct tasks {len({r[3] for r in by_commit})}", 'commits whose subject starts with "<id>: " for a task with a row at --rev')
    if by_commit:
        add("task_commits_first_last", f"{by_commit[0][1]} .. {by_commit[-1][1]}", "author dates (UTC) of the first and last task commit")
    as_of = Counter(r[4] for r in by_commit)
    add("declared_as_of", f"commit {as_of['commit']}; rev {as_of['rev']}", "task commits compared with the row in their own tree, and with the row at --rev")

    def commit_rows(key: str, areas: tuple[str, ...], definition: str) -> None:
        hit = [r for r in by_commit if any(r[col[a]] for a in areas)]
        add(f"commits_outside_{key}", f"{len(hit)} ({pct(len(hit), n)})", definition)
        tasks_all = {r[3] for r in by_commit}
        tasks_hit = {r[3] for r in hit}
        add(f"tasks_outside_{key}", f"{len(tasks_hit)} ({pct(len(tasks_hit), len(tasks_all))})", "tasks with at least one such commit")

    commit_rows("application", ("rust", "web"), "task commits that changed at least one application source file (rust or web) outside the declaration")
    commit_rows("scripts", ("scripts",), "task commits that changed at least one file under scripts/ outside the declaration")
    commit_rows("source", ("rust", "web", "scripts"), "task commits that changed at least one source file (rust, web or scripts) outside the declaration")
    commit_rows("other", ("other",), "task commits that changed at least one file of the area other outside the declaration")

    per_phase: dict[str, list[list[object]]] = defaultdict(list)
    for r in by_commit:
        per_phase[r[2]].append(r)
    for name, _, _ in PHASES:
        rows = per_phase.get(name, [])
        hit = sum(1 for r in rows if r[col["rust"]] or r[col["web"]])
        add(
            f"commits_outside_application_{name.replace(' ', '_')}",
            f"{hit} of {len(rows)} ({pct(hit, len(rows))})",
            "the same, for the task commits authored in the phase (UTC author date)",
        )
    for key in ("commit", "rev"):
        rows = [r for r in by_commit if r[4] == key]
        hit = sum(1 for r in rows if r[col["rust"]] or r[col["web"]])
        add(
            f"commits_outside_application_declared_as_of_{key}",
            f"{hit} of {len(rows)} ({pct(hit, len(rows))})",
            "the same, split by which row the commit was compared with",
        )

    first_flag = 7 + len(AREAS)
    for name, offset in (("shell", 0), ("web", 2)):
        touched = [r for r in by_commit if r[first_flag + offset]]
        unselected = [r for r in touched if not r[first_flag + offset + 1]]
        add(
            f"commits_changing_{name}_files",
            f"{len(touched)} ({pct(len(touched), n)})",
            f"task commits that changed at least one path that the {name} selection recognizes",
        )
        add(
            f"commits_changing_{name}_files_check_not_selected",
            f"{len(unselected)} ({pct(len(unselected), len(touched))} of those); distinct tasks {len({r[3] for r in unselected})}",
            f"of those, commits whose declaration did not select the {name} check",
        )

    write(args.out / "declared-summary.tsv", ["figure", "value", "definition"], summary)
    for key, value, _ in summary:
        print(f"{key}\t{value}")


if __name__ == "__main__":
    main()
